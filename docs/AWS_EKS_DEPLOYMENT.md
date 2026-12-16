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
```

Only run `terraform apply` after reviewing the plan and AWS costs.

## Connect to EKS

```bash
aws eks update-kubeconfig --region us-east-1 --name mediflow-eks
kubectl get nodes
kubectl get pods -n default
```

If the connection times out, check whether your public IP changed and update the EKS API allowlist.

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
