# AWS EKS Deployment Guide

This guide explains how to provision the MediFlow AWS infrastructure, deploy the application to Amazon EKS, connect it to Amazon RDS PostgreSQL, and configure the initial administrator account.

**Important:** The MediFlow AWS deployment is currently running in the configured AWS account. AWS resources can incur ongoing charges. Check the actual resource state and estimated costs before provisioning or making infrastructure changes. Follow [AWS Cleanup Guide](AWS_CLEANUP.md) when you want to stop AWS charges.

## Architecture

- Terraform provisions the AWS infrastructure.
- Amazon EKS runs the MediFlow application.
- Amazon ECR stores Docker images.
- Amazon RDS PostgreSQL stores application data in private subnets.
- AWS Load Balancer Controller manages the Kubernetes Ingress and provisions an Application Load Balancer.
- Helm manages Kubernetes application deployments.
- Jenkins builds, tests, scans and deploys application images.
- Prometheus and Grafana provide monitoring.

## 1. Prerequisites

You need:

- An AWS account with permissions to provision the required infrastructure.
- AWS CLI configured with an administrative deployment identity.
- Terraform 1.5 or later.
- Docker.
- kubectl.
- Helm.
- Git and Python 3.

Verify your AWS identity:

```bash
aws sts get-caller-identity
```

Confirm that the AWS CLI is configured for the intended account before proceeding.

## 2. Configure Terraform

Clone the repository and enter the project directory:

```bash
git clone https://github.com/nikhilyede/mediflow-hospital-management.git
cd mediflow-hospital-management
```

Create the Terraform variables file:

```bash
cp terraform/terraform.tfvars.example terraform/terraform.tfvars
```

### Configure the EKS public endpoint allowlist

Find the public IPv4 address of the network from which you will administer AWS:

```bash
curl -4 https://checkip.amazonaws.com
```

Open `terraform/terraform.tfvars`:

```bash
nano terraform/terraform.tfvars
```

Set the public endpoint allowlist using your actual public IPv4 address:

```hcl
cluster_endpoint_public_access_cidrs = ["YOUR_PUBLIC_IP/32"]
```

For example, if your public IP is `203.0.113.25`:

```hcl
cluster_endpoint_public_access_cidrs = ["203.0.113.25/32"]
```

This is a documentation example, not an address to use in a real deployment.

The `/32` suffix restricts access to exactly one IPv4 address. Do not use `0.0.0.0/0`.

The EKS public endpoint allowlist is different from the VPC CIDR. The VPC uses private addresses inside AWS, while the allowlist controls which public addresses can reach the Kubernetes API endpoint.

If your public IP changes, update the allowlist and apply the reviewed Terraform change before administering the cluster again.

## 3. Review and provision AWS infrastructure

Initialize Terraform:

```bash
terraform -chdir=terraform init
```

Validate the configuration:

```bash
terraform -chdir=terraform validate
```

Review the proposed infrastructure changes:

```bash
terraform -chdir=terraform plan
```

Review the plan and expected AWS costs carefully.

Only when you intentionally want to provision the infrastructure:

```bash
terraform -chdir=terraform apply
```

Review the plan again and confirm the operation.

Terraform provisions the VPC, networking, EKS cluster, worker node group, ECR repository, RDS PostgreSQL database, IAM roles and policies, AWS Load Balancer Controller IAM configuration, and Jenkins IAM authorization.

**Cost warning:** EKS, EC2 worker nodes, RDS, load balancers, storage and related AWS services can incur charges while running.

## 4. Connect to Amazon EKS

Update your local kubeconfig:

```bash
aws eks update-kubeconfig \
  --region us-east-1 \
  --name mediflow-eks
```

Verify the cluster connection:

```bash
kubectl get nodes
kubectl get pods -n default
```

The worker node should eventually report `Ready`.

If the connection times out, verify your public IP and the EKS endpoint allowlist.

## 5. Configure the RDS database connection

Terraform creates the PostgreSQL database with AWS-managed master credentials.

Retrieve the current database endpoint:

```bash
terraform -chdir=terraform output -raw rds_endpoint
```

Retrieve the database name and username:

```bash
terraform -chdir=terraform output -raw rds_database_name
terraform -chdir=terraform output -raw rds_username
```

Open the AWS Helm values file:

```bash
nano helm/mediflow/values-aws.yaml
```

Update the database settings using the current Terraform outputs:

```yaml
database:
  host: YOUR_CURRENT_RDS_ENDPOINT
  port: 5432
  name: mediflow
  user: mediflowadmin
```

Replace the example database name and username if your Terraform variables use different values.

The hostname must be the current RDS endpoint, not an endpoint copied from an earlier deployment. Jenkins also uses this values file, so keep it updated.

The AWS configuration must continue to use:

```yaml
postgres:
  enabled: false
```

This ensures that the application uses Amazon RDS rather than deploying an additional PostgreSQL instance inside Kubernetes.

## 6. Create the Kubernetes application Secret

The application requires an existing Kubernetes Secret named `mediflow-secrets`.

It must contain:

| Secret key | Purpose |
|---|---|
| `secret-key` | Flask application signing secret |
| `postgres-password` | RDS database master password |

Terraform enables AWS-managed RDS master credentials. AWS stores the generated database credentials in Secrets Manager.

Retrieve the secret ARN:

```bash
RDS_SECRET_ARN=$(terraform -chdir=terraform output -raw rds_master_secret_arn)
```

The following procedure retrieves the password without printing it or placing it directly in a command argument.

Run it in Bash:

```bash
set -euo pipefail
umask 077

SECRET_ENV_FILE=$(mktemp)

cleanup() {
  rm -f "$SECRET_ENV_FILE"
}
trap cleanup EXIT

APP_SECRET_KEY=$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')

printf 'secret-key=%s\n' "$APP_SECRET_KEY" > "$SECRET_ENV_FILE"

aws secretsmanager get-secret-value \
  --secret-id "$RDS_SECRET_ARN" \
  --query SecretString \
  --output text |
python3 -c 'import json,sys; print("postgres-password=" + json.load(sys.stdin)["password"])' \
  >> "$SECRET_ENV_FILE"

kubectl create secret generic mediflow-secrets \
  --namespace default \
  --from-env-file="$SECRET_ENV_FILE" \
  --dry-run=client \
  -o yaml |
kubectl apply -f -

unset APP_SECRET_KEY RDS_SECRET_ARN
rm -f "$SECRET_ENV_FILE"
trap - EXIT
```

This expects the standard AWS-managed RDS secret JSON field named `password`.

Verify that the Kubernetes Secret exists without displaying its values:

```bash
kubectl get secret mediflow-secrets -n default
```

Never print, commit or share the secret values.

If the database password is rotated, update the Kubernetes Secret and restart the application deployment so the new password is loaded.

## 7. Install AWS Load Balancer Controller

Terraform creates the controller IAM policy, OIDC provider and dedicated IAM role.

Add the AWS EKS Helm repository:

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
```

Create the controller service account:

```bash
kubectl create serviceaccount aws-load-balancer-controller \
  -n kube-system \
  --dry-run=client -o yaml |
kubectl apply -f -
```

Annotate the service account with the IAM role:

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

kubectl annotate serviceaccount aws-load-balancer-controller \
  -n kube-system \
  eks.amazonaws.com/role-arn="arn:aws:iam::${ACCOUNT_ID}:role/AmazonEKSLoadBalancerControllerRole" \
  --overwrite
```

Install the controller:

```bash
helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller \
  -n kube-system \
  --version 3.6.3 \
  --set clusterName=mediflow-eks \
  --set serviceAccount.create=false \
  --set serviceAccount.name=aws-load-balancer-controller \
  --set region=us-east-1 \
  --set vpcId="$(terraform -chdir=terraform output -raw vpc_id)"
```

Wait for the controller:

```bash
kubectl rollout status deployment/aws-load-balancer-controller \
  -n kube-system \
  --timeout=180s
```

The controller must be installed before deploying the application Ingress.

## 8. Prepare for the first application deployment

A newly created Amazon ECR repository does not contain a MediFlow image. Do not run a manual Helm installation before an image has been pushed to ECR.

The recommended first deployment uses Jenkins. The pipeline builds the application image, runs automated tests and Trivy scans, pushes the image to ECR, and deploys it to EKS using Helm.

Verify that the Kubernetes Secret exists with `kubectl get secret mediflow-secrets -n default` and confirm that `helm/mediflow/values-aws.yaml` contains the current RDS endpoint.

Continue to [Section 9: Configure Jenkins CI/CD](#9-configure-jenkins-cicd), complete the Jenkins setup, and run the `MediFlow-CI-CD` pipeline.

After the first deployment succeeds, continue to Section 10 to verify application readiness. Then follow Section 11 to create the initial administrator.

Use Jenkins for subsequent application releases. Manual Helm deployment is useful for troubleshooting when the required image tag already exists in ECR.

## 9. Configure Jenkins CI/CD

The current Jenkins deployment runs on a dedicated EC2 instance with an attached IAM instance profile. The EC2 role is named `mediflow-jenkins-ec2-role` and is defined in `terraform/jenkins-ec2.tf`.

Jenkins obtains temporary AWS credentials from the EC2 instance role. The current pipeline does not require long-lived AWS access keys or static AWS credentials in Jenkins Credentials.

The role permissions support the pipeline operations, including ECR image pushes, EKS deployment in the `default` namespace, RDS description and the required Secrets Manager access.

The repository also contains a separate IAM user named `mediflow-jenkins` in `terraform/jenkins.tf`. This is a legacy configuration and is not the identity used by the current Jenkins EC2 pipeline.

Verify the AWS identity from the Jenkins agent using:

```bash
aws sts get-caller-identity
```

Configure the Jenkins Pipeline job to use the repository `Jenkinsfile`.

Access the Jenkins management interface through AWS Systems Manager Session Manager port forwarding. Do not expose the Jenkins management interface publicly.

See [Jenkins CI/CD Guide](JENKINS.md) for the complete setup and verification procedure.

Terraform infrastructure provisioning is separate from the Jenkins application deployment pipeline.


## 10. Verify application readiness

Get the Ingress details:

```bash
kubectl get ingress mediflow -n default
```

Wait for the Ingress to receive an Application Load Balancer hostname:

```bash
kubectl get ingress mediflow -n default -w
```

Use the assigned hostname to check readiness:

```bash
curl -i http://YOUR_ALB_HOSTNAME/ready
```

A successful readiness check returns HTTP 200.

If the hostname is not assigned, inspect the controller logs and Ingress events:

```bash
kubectl describe ingress mediflow -n default

kubectl logs deployment/aws-load-balancer-controller \
  -n kube-system \
  --tail=100
```

## 11. Create the initial administrator

MediFlow does not automatically create an administrator account. There are no default login credentials.

After the application is deployed and connected to its database, run:

```bash
kubectl exec -it -n default deploy/mediflow -- \
  flask --app run.py create-admin
```

Follow the interactive prompts:

1. Enter an administrator username.
2. Enter a password.
3. Confirm the password.

The password must contain at least 12 characters. MediFlow stores a password hash rather than the plaintext password.

Create an administrator separately for each environment database. Store the credentials securely.

See [Access Control Guide](ACCESS_CONTROL.md) for staff roles and account management.

## 12. Monitoring

Monitoring manifests are maintained in `k8s/monitoring/`.

Check monitoring resources:

```bash
kubectl get pods -n monitoring
kubectl get services -n monitoring
```

See [Monitoring Guide](MONITORING.md) for deployment and access instructions.

## 13. Cost management and cleanup

AWS resources can continue generating charges even when the application is not being used.

Before retiring the environment:

1. Create an RDS snapshot if database retention is required.
2. Verify that the snapshot is available.
3. Review the Terraform destruction plan.
4. Destroy the infrastructure only when you intend to retire it.
5. Verify that billable resources have been removed.

The current Terraform RDS configuration uses `skip_final_snapshot = true` and disables deletion protection. Destroying the database can permanently delete its data.

Follow the [AWS Cleanup Guide](AWS_CLEANUP.md) before removing infrastructure.

## Important notes

- Keep AWS credentials, database passwords, Flask secrets, kubeconfig files and Terraform state out of Git.
- Use fictional demonstration records only.
- MediFlow is a portfolio project and is not certified for production healthcare use.
