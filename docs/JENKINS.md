# Jenkins CI/CD and Trivy

## Pipeline stages

The Jenkinsfile deploys MediFlow to Amazon EKS.

1. Checks out source code from GitHub.
2. Configures AWS credentials and EKS kubeconfig.
3. Builds the Docker image.
4. Runs the Pytest test suite.
5. Scans source files with Trivy.
6. Scans the Docker image with Trivy.
7. Pushes the versioned image to Amazon ECR.
8. Deploys the image to Amazon EKS using Helm.
9. Verifies the Kubernetes rollout and application readiness.

The pipeline fails when Trivy reports HIGH or CRITICAL vulnerabilities.

## Jenkins configuration

- Pipeline job: MediFlow-CI-CD.
- Pipeline definition: Pipeline script from SCM.
- Source repository: the MediFlow GitHub repository.
- Branch: main.
- Pipeline file: Jenkinsfile.
- Agent: agent any, as configured in the Jenkinsfile.

## Required tools

The Jenkins agent requires Git, Docker with access to the Docker daemon, AWS CLI, kubectl, Helm, Trivy, and curl.

## AWS credentials

Configure these credentials securely in Jenkins Credentials:

- aws-access-key-id
- aws-secret-access-key

The pipeline uses these credentials to authenticate with AWS, access ECR, and connect to EKS. The AWS identity needs ECR permissions, EKS cluster access, and Kubernetes authorization for deployment operations. Never put credentials in the Jenkinsfile or repository.

## Deployment configuration

- AWS region: us-east-1.
- EKS cluster: mediflow-eks.
- ECR repository: mediflow.
- Kubernetes namespace: default.
- Helm chart: helm/mediflow.
- AWS values: helm/mediflow/values-aws.yaml.
- Kubernetes Secret: mediflow-secrets.

Jenkins deploys application updates to existing infrastructure. Terraform provisioning is a separate process and is not run by this pipeline.

## Verification

After a successful build, verify the deployment with:

```bash
kubectl get pods -n default
kubectl rollout status deployment/mediflow -n default
kubectl get ingress mediflow -n default
```

The pipeline verifies readiness through a temporary local port-forward to the Kubernetes deployment and requests /ready. It does not depend on the public ALB URL.

## Security notes

- Use dedicated Jenkins credentials and least-privilege AWS permissions.
- Restrict access to the Jenkins controller and agents.
- Docker daemon access provides significant privileges.
- Review Trivy findings before releasing images.
- Never commit secrets, kubeconfig files, or Terraform state.
