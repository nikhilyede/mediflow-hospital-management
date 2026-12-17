# MediFlow Jenkins CI/CD Guide

This guide explains how to configure Jenkins to build, test, scan, and deploy MediFlow to Amazon EKS.

The pipeline is defined in the repository's `Jenkinsfile`. Terraform provisions the AWS infrastructure and Jenkins IAM permissions separately.

## 1. CI/CD pipeline overview

The Jenkins pipeline performs these stages:

1. **Checkout** – retrieves the application source code from GitHub.
2. **AWS authentication** – verifies the configured AWS identity.
3. **Connect to EKS** – updates kubeconfig and checks cluster access.
4. **Build** – builds the MediFlow Docker image.
5. **Test** – runs the application test suite.
6. **Security scan** – scans the filesystem and Docker image with Trivy.
7. **Push image** – authenticates to Amazon ECR and pushes the versioned image.
8. **Deploy** – deploys the image to EKS using Helm.
9. **Verify** – checks the Kubernetes rollout and application readiness endpoint.

The Docker image tag is based on the Jenkins build number.

## 2. Jenkins prerequisites

Install Jenkins and configure an agent with the following tools:

| Tool | Purpose |
|---|---|
| Git | Clone the source repository |
| Docker | Build and push container images |
| AWS CLI | Authenticate with AWS and access EKS/ECR |
| kubectl | Interact with the Kubernetes cluster |
| Helm | Deploy the application |
| Trivy | Scan source files and container images |
| curl | Verify application readiness |

The Jenkins agent must be able to access the Docker daemon. Its network must also allow access to AWS services and the EKS cluster endpoint.

Verify the tools on the Jenkins agent:

```bash
git --version
docker --version
aws --version
kubectl version --client
helm version
trivy --version
curl --version
```

## 3. Provision Jenkins AWS permissions

The Terraform configuration in `terraform/jenkins.tf` creates a dedicated IAM user named `mediflow-jenkins`.

Its permissions include:

- Authenticate to Amazon ECR.
- Push images to the MediFlow ECR repository.
- Describe the MediFlow EKS cluster.
- Access the EKS cluster through an EKS access entry.
- Perform administrative operations within the Kubernetes `default` namespace through the associated EKS access policy.

The EKS access policy is namespace-scoped. It does not grant Jenkins cluster-wide Kubernetes administrator access.

Provision the Terraform infrastructure before configuring Jenkins credentials. See the [AWS EKS Deployment Guide](AWS_EKS_DEPLOYMENT.md).

### Create the IAM access key

After Terraform has created the IAM user:

1. Sign in to the AWS Management Console.
2. Open **IAM**.
3. Select **Users**.
4. Open `mediflow-jenkins`.
5. Select **Security credentials**.
6. Under **Access keys**, choose **Create access key**.
7. Select the appropriate use case for your Jenkins environment.
8. Complete the creation process.
9. Securely save the access key ID and secret access key.

AWS displays the secret access key only when it is created. Store it securely.

Do not use the Terraform deployment administrator's access keys as Jenkins credentials. Use the dedicated `mediflow-jenkins` identity.

If Jenkins runs on AWS infrastructure with a suitable IAM role, prefer temporary role credentials instead of long-lived access keys.

## 4. Configure Jenkins credentials

Open the Jenkins dashboard.

Navigate to:

**Manage Jenkins → Credentials → System → Global credentials → Add Credentials**

Create the following two credentials.

### AWS access key ID

| Field | Value |
|---|---|
| Kind | Secret text |
| Secret | IAM access key ID |
| ID | `aws-access-key-id` |
| Description | MediFlow Jenkins AWS access key ID |

### AWS secret access key

| Field | Value |
|---|---|
| Kind | Secret text |
| Secret | IAM secret access key |
| ID | `aws-secret-access-key` |
| Description | MediFlow Jenkins AWS secret access key |

The credential IDs must match the IDs referenced in the `Jenkinsfile`.

Do not paste credentials into the Jenkinsfile, repository, or build parameters.

## 5. Configure the Jenkins Pipeline job

Create a new Jenkins job:

1. Select **New Item**.
2. Enter the job name `MediFlow-CI-CD`.
3. Select **Pipeline**.
4. Select **OK**.
5. Find the **Pipeline** section.
6. Set **Definition** to `Pipeline script from SCM`.
7. Set **SCM** to `Git`.
8. Enter the repository URL:

   ```text
   https://github.com/nikhilyede/mediflow-hospital-management.git
   ```

9. Set the branch specifier to:

   ```text
   */main
   ```

10. Set **Script Path** to:

    ```text
    Jenkinsfile
    ```

11. Save the job.

The repository must be accessible to the Jenkins agent. If it is private, configure the appropriate Git credentials in Jenkins.

## 6. Verify deployment prerequisites

Before running the pipeline, verify that:

- Terraform infrastructure has been provisioned successfully.
- The EKS cluster and worker nodes are available.
- The Jenkins IAM user and EKS access entry have been created.
- The `mediflow` ECR repository exists.
- The `mediflow-secrets` Kubernetes Secret exists in the `default` namespace.
- `helm/mediflow/values-aws.yaml` contains the current RDS endpoint.
- The AWS Load Balancer Controller is installed.
- The Jenkins agent has the required tools and network access.

Check the EKS cluster and Kubernetes resources using the Jenkins IAM identity:

```bash
aws eks update-kubeconfig \
  --region us-east-1 \
  --name mediflow-eks

kubectl get nodes
kubectl get pods -n default
kubectl get secret mediflow-secrets -n default
```

The AWS database hostname in `values-aws.yaml` must be updated whenever the RDS database is recreated. Jenkins uses this file during deployment.

## 7. Run the pipeline

Open the `MediFlow-CI-CD` job and select **Build Now**.

Open the running build and select **Console Output** to follow each stage.

The pipeline:

- Builds and tests the application.
- Runs Trivy filesystem and image scans.
- Fails the security scan when HIGH or CRITICAL vulnerabilities are detected, subject to the configured `--ignore-unfixed` option.
- Pushes the build-number-tagged image to ECR.
- Deploys the image using Helm.
- Waits for the Kubernetes deployment rollout.
- Uses a temporary port-forward to check the application's `/ready` endpoint.

Terraform is not executed by the Jenkins pipeline.

## 8. Verify the deployment

The pipeline health check uses a temporary `kubectl port-forward` and checks `http://127.0.0.1:18081/ready`.

The following commands provide additional manual verification through the public Application Load Balancer.

After a successful build, check the deployment:

```bash
kubectl get deployment mediflow -n default
kubectl get pods -n default
kubectl get services -n default
kubectl get ingress -n default
```

Check the deployment rollout:

```bash
kubectl rollout status deployment/mediflow \
  -n default \
  --timeout=180s
```

Check the Ingress hostname:

```bash
kubectl get ingress mediflow -n default
```

The application should return HTTP 200 from its readiness endpoint:

```text
http://YOUR_ALB_HOSTNAME/ready
```

## 9. Troubleshooting

### AWS authentication failure

Verify that:

- Both Jenkins credentials exist.
- Their IDs exactly match the `Jenkinsfile`.
- The access key belongs to `mediflow-jenkins`.
- The access key is active.
- The Jenkins agent can reach AWS APIs.

### EKS authorization failure

Check that:

- The Terraform EKS access entry exists for `mediflow-jenkins`.
- The EKS access policy association is active.
- The required Kubernetes resources are in the `default` namespace.

### ECR push failure

Verify that:

- The ECR repository exists.
- Jenkins is using the correct AWS account and region.
- The Jenkins IAM policy allows pushing to the MediFlow repository.

### Helm deployment failure

Inspect the deployment and Helm release:

```bash
kubectl get pods -n default
kubectl describe deployment mediflow -n default
helm status mediflow -n default
```

Verify the RDS endpoint in `helm/mediflow/values-aws.yaml` and confirm that `mediflow-secrets` exists.

### Application readiness failure

Inspect application logs:

```bash
kubectl logs deployment/mediflow -n default --tail=100
```

Check the database endpoint, Kubernetes Secret, and pod readiness.

## 10. Security recommendations

- Use a dedicated IAM identity for Jenkins rather than AWS administrator credentials.
- Prefer temporary IAM role credentials when Jenkins runs on AWS.
- Protect Jenkins credentials and restrict access to Jenkins administrators.
- Never commit AWS keys, application secrets, database passwords, or Terraform state.
- Keep the EKS public endpoint allowlist restricted to trusted IP addresses.
- Review Trivy findings before deploying images.
- Use only fictional demonstration records in MediFlow.

## Related documentation

- [AWS EKS Deployment Guide](AWS_EKS_DEPLOYMENT.md)
- [Security Guide](SECURITY.md)
- [Access Control Guide](ACCESS_CONTROL.md)
- [Monitoring Guide](MONITORING.md)
- [AWS Cleanup Guide](AWS_CLEANUP.md)
