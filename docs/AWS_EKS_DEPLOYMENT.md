# AWS EKS Deployment Guide

## Architecture

- Terraform provisions AWS infrastructure.
- Amazon EKS runs the MediFlow application.
- Amazon ECR stores Docker images.
- Amazon RDS PostgreSQL stores application data in private subnets.
- An Application Load Balancer provides external HTTP access.
- Helm manages Kubernetes deployments.
- Jenkins builds, tests, scans, and deploys application images.
- Prometheus and Grafana provide monitoring.

## Prerequisites

AWS CLI, Terraform 1.5+, Docker, kubectl, Helm, and appropriate AWS IAM permissions.

Verify your AWS identity:

```bash
aws sts get-caller-identity
```

## Configure Terraform

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
nano terraform.tfvars
```

Set `cluster_endpoint_public_access_cidrs` to your current public IP with `/32`. Never use `0.0.0.0/0`.

Review infrastructure changes before applying:

```bash
terraform init
terraform validate
terraform plan
cd ..
```

If the plan is approved, run `terraform -chdir=terraform apply` from the repository root. Review the AWS costs before confirming.

## Connect to EKS

```bash
aws eks update-kubeconfig --region us-east-1 --name mediflow-eks
kubectl get nodes
kubectl get pods -n default
```

If the connection times out, check whether your public IP changed and update the EKS API allowlist.

## Install AWS Load Balancer Controller

Terraform creates the IAM policy, OIDC provider, and controller IAM role. Install the controller after connecting to EKS and before deploying MediFlow.

```bash
helm repo add eks https://aws.github.io/eks-charts
helm repo update eks
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
kubectl create serviceaccount aws-load-balancer-controller -n kube-system --dry-run=client -o yaml | kubectl apply -f -
kubectl annotate serviceaccount aws-load-balancer-controller -n kube-system eks.amazonaws.com/role-arn=arn:aws:iam::${ACCOUNT_ID}:role/AmazonEKSLoadBalancerControllerRole --overwrite
helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller -n kube-system --version 3.6.3 --set clusterName=mediflow-eks --set serviceAccount.create=false --set serviceAccount.name=aws-load-balancer-controller --set region=us-east-1 --set vpcId=$(terraform -chdir=terraform output -raw vpc_id)
kubectl rollout status deployment/aws-load-balancer-controller -n kube-system --timeout=180s
```

Run these commands only after Terraform has created the cluster and EKS kubeconfig is configured. The initial Helm installation installs the controller CRDs.

## Verify application resources

```bash
kubectl get secret mediflow-secrets -n default
kubectl get deployment,service,ingress -n default
helm list -n default
```

The AWS Helm configuration is `helm/mediflow/values-aws.yaml`. Database credentials are provided through the existing Kubernetes Secret `mediflow-secrets`. Never print or commit secret values.

## Deploy with Helm

Jenkins normally performs application deployments. For a manual deployment, verify that the required ECR image and Kubernetes Secret already exist:

```bash
helm upgrade --install mediflow ./helm/mediflow --namespace default -f helm/mediflow/values-aws.yaml --wait --timeout 5m
kubectl rollout status deployment/mediflow -n default --timeout=180s
```

## Create the initial administrator

MediFlow does not automatically create an administrator account. There are no default login credentials. After deploying the application and configuring its database, create the initial administrator interactively:

```bash
kubectl exec -it -n default deploy/mediflow -- flask --app run.py create-admin
```

Enter an administrator username and a password of at least 12 characters when prompted, then confirm the password. The application stores a password hash, not the plaintext password. Create the account separately for each environment database and keep the credentials in a secure password manager.

## Verify readiness

```bash
kubectl get ingress mediflow -n default
curl -i http://YOUR_ALB_HOSTNAME/ready
```

Successful readiness verification returns HTTP 200.

## Jenkins CI/CD

The Jenkinsfile checks out GitHub code, configures AWS access, builds the Docker image, runs Pytest, scans the filesystem and image with Trivy, pushes the image to ECR, deploys through Helm, and verifies rollout and readiness.

Terraform infrastructure provisioning is separate from the Jenkins application pipeline. See [Jenkins Guide](JENKINS.md).

## Monitoring

Monitoring manifests are in `k8s/monitoring/`.

```bash
kubectl get pods -n monitoring
kubectl get services -n monitoring
```

See [Monitoring Guide](MONITORING.md).

## Cost and cleanup warning

AWS EKS, EC2, RDS, load balancers, and storage can incur charges. Before destroying infrastructure, create and verify an RDS snapshot. Terraform currently uses `skip_final_snapshot = true`; database destruction can permanently delete data.

Follow [AWS Cleanup Guide](AWS_CLEANUP.md) only when ready to retire the deployment.

Use fictional demonstration records only. This project is not certified for production healthcare use.
