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

Before configuring the EKS endpoint allowlist, understand which IP address is required.

### Find the public IPv4 address used for AWS access

Run this command from the computer and network that you intend to use for AWS CLI and `kubectl` access:

```bash
curl -4 https://checkip.amazonaws.com
```

The command displays the public IPv4 address seen by the internet. Use this address, not your computer's private LAN address (often something like `192.168.x.x`), and not the AWS VPC CIDR.

If you are connected through a VPN or corporate proxy, the displayed address may be the VPN or proxy's public outbound address. Use the address for the network path from which you will actually administer the cluster.

### Configure the EKS public endpoint CIDR

From the repository root:

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars
nano terraform.tfvars
cd ..
```

In `terraform.tfvars`, replace the example value with your public IPv4 address followed by `/32`:

```hcl
cluster_endpoint_public_access_cidrs = ["YOUR_PUBLIC_IP/32"]
```

For example, if the command returned `203.0.113.25`, the configuration would be:

```hcl
cluster_endpoint_public_access_cidrs = ["203.0.113.25/32"]
```

`203.0.113.25` is a reserved documentation example. Replace it with the actual address returned by the command. Do not copy the example address into a real deployment.

**What does `/32` mean?**

CIDR notation describes an IP address range. An IPv4 address followed by `/32` allows exactly that one IPv4 address. This is preferable to allowing a broad range when only one administrator's current network needs access.

**Why is this setting needed?**

The EKS Kubernetes API endpoint is used by tools such as `kubectl` to administer the cluster. Restricting its public access CIDRs means only the listed public IP addresses can reach the public endpoint. This is a network-level restriction; it is not a MediFlow website login or staff-role setting.

**Do not use `0.0.0.0/0`.** That value allows connections to the public endpoint from every IPv4 address. Keep the allowlist restricted to the networks that genuinely need access.

### Do not confuse the two CIDR settings

- `cluster_endpoint_public_access_cidrs` is the public IPv4 allowlist for reaching the EKS Kubernetes API endpoint.
- The VPC CIDR, such as `10.20.0.0/16` in the Terraform network configuration, is the private IP address range used inside the AWS virtual network.

They serve different purposes. Do not put the VPC CIDR or a private LAN address in the public endpoint allowlist.

The Terraform EKS configuration enables both private and public endpoint access. The public CIDR allowlist restricts access through the public endpoint; private endpoint access is handled through network connectivity inside the VPC.

### If your public IP changes

Some home and office internet connections use a changing public IP address. If your public IP changes, the old `/32` entry will no longer match your current address, and `kubectl` access through the public endpoint may time out.

1. Run `curl -4 https://checkip.amazonaws.com` again.
2. Update `cluster_endpoint_public_access_cidrs` in `terraform/terraform.tfvars` with the new address and `/32`.
3. Review the Terraform plan and apply the endpoint configuration change when you intentionally manage an existing EKS deployment.

Do not broaden the allowlist to `0.0.0.0/0` just to work around a changed IP address.

### Review Terraform before provisioning

From the repository root:

```bash
terraform -chdir=terraform init
terraform -chdir=terraform validate
terraform -chdir=terraform plan
```

Review the plan and estimated AWS costs before approving any infrastructure changes. Only if you intentionally want to provision or update the AWS infrastructure, run:

```bash
terraform -chdir=terraform apply
```

This project previously had its AWS infrastructure destroyed to avoid ongoing charges. These instructions document a future deployment; do not run `apply` unless you deliberately intend to create or update billable AWS resources.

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
