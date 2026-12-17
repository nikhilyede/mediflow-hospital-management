# MediFlow — End-to-End DevOps Project

MediFlow is an end-to-end DevOps portfolio project demonstrating how a Flask application can be built, tested, security-scanned, containerized, deployed, and monitored using modern DevOps tools.

The primary cloud deployment architecture uses **AWS EKS, Amazon ECR, Terraform, Jenkins, Docker, Helm, Trivy, Prometheus, and Grafana**. Docker Compose and Minikube provide alternative environments for local development and testing.

> **Educational project:** Use fictional records only. Never enter real patient information or use this application for clinical decisions. MediFlow is not a certified healthcare or billing system.

## Quick navigation

- [Project architecture](#devops-architecture)
- [AWS EKS deployment](#aws-eks-deployment)
- [Create the initial administrator](#create-the-initial-administrator)
- [Jenkins CI/CD pipeline](#jenkins-cicd-pipeline)
- [Terraform infrastructure](#infrastructure-provisioning-with-terraform)
- [Monitoring and observability](#monitoring-and-observability)
- [Local Docker Compose deployment](#local-deployment-with-docker-compose)
- [Application features](#application-features)
- [DevOps screenshots](#devops-implementation-screenshots)
- [Documentation](#project-documentation)
- [AWS cleanup](docs/AWS_CLEANUP.md)

## DevOps technology stack

| DevOps area | Tools |
|---|---|
| Source control | Git, GitHub |
| CI/CD automation | Jenkins |
| Containerization | Docker |
| Container registry | Amazon ECR |
| Orchestration | Kubernetes, Amazon EKS |
| Deployment management | Helm |
| Infrastructure as Code | Terraform |
| Security scanning | Trivy |
| Monitoring | Prometheus, Grafana |
| Application | Python, Flask, PostgreSQL |
| Cloud platform | Amazon Web Services (AWS) |

## DevOps architecture

MediFlow demonstrates an end-to-end application delivery and infrastructure workflow.

```mermaid
flowchart TD
    A[GitHub Repository] --> B[Jenkins CI/CD]
    B --> C[Pytest]
    C --> D[Trivy Security Scans]
    D --> E[Docker Image Build]
    E --> F[Amazon ECR]
    F --> G[Helm Deployment]
    G --> H[AWS EKS]
    H --> I[AWS Load Balancer Controller]
    I --> J[Application Load Balancer]
    J --> K[MediFlow Flask Application]
    K --> L[Amazon RDS PostgreSQL]
    K --> M[Prometheus]
    M --> N[Grafana]

    T[Terraform] --> O[AWS Infrastructure]
    O --> H
    O --> F
    O --> L
```

Terraform provisions the AWS infrastructure. Jenkins automates application testing, security scanning, image publishing, and Kubernetes deployment.

## AWS EKS deployment

Amazon EKS is the primary Kubernetes deployment environment documented for MediFlow.

The AWS deployment uses:

- Amazon VPC for network isolation.
- Amazon EKS for Kubernetes orchestration.
- Amazon EC2 worker nodes for application workloads.
- Amazon ECR for Docker image storage.
- Amazon RDS PostgreSQL for the application database.
- Helm for application deployment.
- AWS Load Balancer Controller to provision an Application Load Balancer.
- Terraform to provision and manage AWS infrastructure.

**AWS deployment status:** The deployment configuration is maintained in this repository, but AWS infrastructure is not assumed to be running. Provisioning AWS resources can incur charges.

### Deployment procedure

Follow the detailed guide for the complete deployment process:

**[Open the AWS EKS Deployment Guide](docs/AWS_EKS_DEPLOYMENT.md)**

The guide covers the deployment workflow:

1. Prepare AWS CLI, Terraform, Docker, kubectl, and Helm.
2. Configure AWS identity and the EKS API endpoint access restrictions.
3. Initialize Terraform and review the infrastructure plan.
4. Provision the AWS infrastructure when ready.
5. Configure kubectl access to the EKS cluster.
6. Configure the required Kubernetes application secrets.
7. Install the AWS Load Balancer Controller.
8. Configure Jenkins and run the initial CI/CD pipeline to build, scan, push, and deploy MediFlow.
9. Verify the application deployment and database connectivity.
10. Access the application through its load balancer endpoint.

**Important:** Complete the prerequisites in the deployment guide before creating an administrator. The application requires the Kubernetes Secret `mediflow-secrets`, containing the `secret-key` and `postgres-password` keys. Never commit actual secret values to Git.

## Create the initial administrator

MediFlow does not automatically create an administrator account and does not ship with default login credentials.

The initial administrator is an application-level account stored in the application's database. It is separate from AWS IAM permissions and Kubernetes cluster access.

After completing the AWS infrastructure, database, Kubernetes Secret, and Load Balancer Controller setup in the [AWS EKS deployment guide](docs/AWS_EKS_DEPLOYMENT.md), configure Jenkins and run the initial CI/CD pipeline to deploy MediFlow. Verify that the application can connect to its database, then run:

```bash
kubectl exec -it -n default deploy/mediflow -- flask --app run.py create-admin
```

The command runs interactively inside the deployed application container.

You will be prompted for:

- Administrator username.
- Administrator password.
- Password confirmation.

The password must contain at least 12 characters. Password input is hidden, passwords are stored as hashes, and duplicate usernames are rejected.

After successful creation, open the MediFlow application using its load balancer URL and sign in with the administrator credentials you created.

**Security notes:**

- Create an administrator separately for each environment because each environment has its own database.
- Store administrator credentials in a secure password manager.
- Never put passwords in source code, README files, shell scripts, or Git.
- Creating an application administrator does not grant AWS permissions or Kubernetes access.

See the [Access Control Guide](docs/ACCESS_CONTROL.md) for application roles and permissions.

## Jenkins CI/CD pipeline

Jenkins automates the application delivery workflow using the repository's `Jenkinsfile`.

The pipeline performs these stages:

1. Checks out application source code from GitHub.
2. Configures AWS credentials and connects to the EKS cluster.
3. Builds the Docker image.
4. Runs automated tests using Pytest.
5. Scans the source filesystem using Trivy.
6. Scans the Docker image using Trivy.
7. Pushes the versioned image to Amazon ECR.
8. Deploys the application to Amazon EKS using Helm.
9. Verifies the Kubernetes rollout and application readiness.

The pipeline fails when Trivy detects fixable HIGH or CRITICAL vulnerabilities during filesystem or container image scans.

### Jenkins prerequisites

The Jenkins agent requires:

- Git
- Docker with access to the Docker daemon
- AWS CLI
- kubectl
- Helm
- Trivy
- curl

Configure the AWS credentials in Jenkins Credentials using the IDs expected by the Jenkinsfile:

- `aws-access-key-id`
- `aws-secret-access-key`

Use a dedicated IAM identity with the required ECR permissions and EKS access. AWS authentication alone does not automatically grant Kubernetes deployment permissions.

**Important:** Terraform infrastructure provisioning is separate from the Jenkins application pipeline. Jenkins deploys application updates to existing infrastructure; it does not run `terraform apply`.

See the [Jenkins CI/CD Guide](docs/JENKINS.md) for configuration and deployment details.

## Infrastructure provisioning with Terraform

Terraform manages the AWS infrastructure required by MediFlow.

The configuration in the `terraform/` directory defines:

- Amazon VPC and public/private subnets.
- Amazon EKS cluster: `mediflow-eks`.
- EKS worker node group: `mediflow-workers`.
- Amazon ECR container image repository.
- Private Amazon RDS PostgreSQL database.
- EKS cluster and worker node IAM roles.
- OIDC provider and IAM permissions for the AWS Load Balancer Controller.

Terraform commands and infrastructure provisioning instructions are documented in the [AWS EKS Deployment Guide](docs/AWS_EKS_DEPLOYMENT.md).

Review the Terraform plan before provisioning. AWS resources such as EKS, EC2, RDS, load balancers, and storage can incur ongoing charges.

## Monitoring and observability

MediFlow includes Prometheus and Grafana monitoring configurations.

- `/live` — application liveness endpoint.
- `/ready` — application readiness endpoint.
- `/metrics` — application metrics endpoint.
- Prometheus collects application metrics.
- Grafana displays monitoring dashboards.
- Metrics include application availability and aggregate counts.
- Patient names and personal records are not exposed through these application metrics.

See the [Monitoring Guide](docs/MONITORING.md) for local and Kubernetes monitoring instructions.

## Local deployment with Docker Compose

Docker Compose provides an alternative way to run MediFlow locally with PostgreSQL, without provisioning AWS infrastructure.

### Prerequisites

- Docker Engine
- Docker Compose plugin
- Git

### 1. Clone the repository

```bash
git clone https://github.com/nikhilyede/mediflow-hospital-management.git
cd mediflow-hospital-management
```

### 2. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env` and configure unique, strong application and database secrets. Do not commit this file.

### 3. Start the application

```bash
docker compose up --build -d
docker compose ps
```

### 4. Create the initial administrator

```bash
docker compose exec app flask --app run.py create-admin
```

Follow the interactive prompts to create the administrator account.

### 5. Open MediFlow

```text
http://127.0.0.1:8001
```

### Useful Docker Compose commands

```bash
docker compose logs -f app
docker compose restart app
docker compose ps
docker compose down
```

Docker Compose preserves database data in its named volume when using `docker compose down`. Avoid `docker compose down -v` unless you intentionally want to delete the database volume and its data.

See the [Docker Deployment Guide](docs/DOCKER.md) for complete instructions.

## Application features

- Patient registration and management.
- Doctor and staff management.
- Appointment scheduling.
- Role-based access control.
- Billing and invoice management.
- Payment tracking.
- Service catalogue and GST management.

## DevOps implementation screenshots

The following screenshots demonstrate the project's DevOps implementation.

### Jenkins CI/CD pipeline

[![Jenkins CI/CD](docs/screenshots/11-jenkins-cicd-pipeline.png)](docs/screenshots/11-jenkins-cicd-pipeline.png)

### Kubernetes deployment on AWS EKS

[![EKS deployment](docs/screenshots/12-eks-deployment.png)](docs/screenshots/12-eks-deployment.png)

### Prometheus and Grafana monitoring

[![Grafana dashboard](docs/screenshots/13-grafana-monitoring-dashboard.png)](docs/screenshots/13-grafana-monitoring-dashboard.png)

## Application screenshots

| Application feature | Screenshot |
|---|---|
| Login | ![Login](docs/screenshots/01-login-page.png) |
| Dashboard | ![Dashboard](docs/screenshots/02-dashboard.png) |
| Patient management | ![Patient management](docs/screenshots/03-patient-registration.png) |
| Doctor management | ![Doctor management](docs/screenshots/04-doctors-management.png) |
| Appointment scheduling | ![Appointment scheduling](docs/screenshots/05-appointment-scheduling.png) |
| Staff accounts | ![Staff accounts](docs/screenshots/06-staff-accounts.png) |
| Billing and invoices | ![Billing](docs/screenshots/07-billing-create-invoice.png) |
| Invoice register and payments | ![Invoice register](docs/screenshots/08-billing-invoice-register-and-payments.png) |
| Service catalogue | ![Service catalogue](docs/screenshots/09-service-price-catalogue.png) |
| Service catalogue list | ![Service catalogue list](docs/screenshots/10-service-price-catalogue-list.png) |

## Project documentation

| Guide | Description |
|---|---|
| [AWS EKS Deployment](docs/AWS_EKS_DEPLOYMENT.md) | AWS infrastructure, EKS access, application deployment, and readiness |
| [AWS Cleanup](docs/AWS_CLEANUP.md) | Review and destroy AWS infrastructure safely |
| [Jenkins CI/CD](docs/JENKINS.md) | Jenkins pipeline configuration and execution |
| [Monitoring](docs/MONITORING.md) | Prometheus and Grafana |
| [Architecture](docs/ARCHITECTURE.md) | Application and infrastructure architecture |
| [Security](docs/SECURITY.md) | Security controls and operational considerations |
| [Access Control](docs/ACCESS_CONTROL.md) | Roles, permissions, and administrator management |
| [Backup and Restore](docs/BACKUP_RESTORE.md) | Database backup and recovery |

### Alternative environment guides

- [Docker Compose](docs/DOCKER.md)
- [Local Python Development](docs/LOCAL_SETUP.md)
- [Kubernetes with Minikube](docs/KUBERNETES.md)

## Important notes

- This is an educational DevOps portfolio project, not a production-certified healthcare platform.
- The documented AWS deployment is a learning environment, not a highly available production system.
- The current application endpoint uses HTTP. HTTPS requires a domain and TLS certificate configuration.
- AWS infrastructure is not assumed to be running.
- Review AWS costs and follow the cleanup guide when finished.
- Create and verify an RDS snapshot before destroying infrastructure if database data must be retained.
- Never commit credentials, `.env` files, Terraform state, or sensitive configuration.

## Author

**Nikhil Yede**

[GitHub](https://github.com/nikhilyede) | [LinkedIn](https://www.linkedin.com/in/nikhil-yede/)
