# MediFlow — End-to-End DevOps Project

MediFlow is an end-to-end DevOps portfolio project that demonstrates how a web application can be built, tested, security-scanned, containerized, deployed, and monitored using modern DevOps tools.

The project includes an AWS EKS deployment configuration using Jenkins CI/CD, Terraform, Docker, Helm, Trivy, Prometheus, and Grafana. Local Docker Compose deployment and application tests have been verified; AWS infrastructure is not assumed to be running.

> **Educational project:** Use fictional records only. Never enter real patient information or use this application for clinical decisions. It is not a certified healthcare or billing system.

## Quick navigation

- [📸 Project screenshots](#devops-implementation-screenshots)
- [Initial administrator setup](#initial-mediflow-administrator-account)
- [Application screenshots](#application-screenshots)
- [CI/CD pipeline](#cicd-pipeline)
- [Terraform infrastructure](#infrastructure-provisioning-with-terraform)
- [Local Docker deployment](#run-locally-with-docker-compose)
- [Kubernetes deployment on EKS](#kubernetes-deployment-on-eks)
- [AWS cleanup](docs/AWS_CLEANUP.md)
- [Monitoring with Grafana](#monitoring-and-observability)
- [Application features](#application-features)
- [Deployment documentation](#deployment-documentation)
- [Other setup guides](#other-setup-guides)

## DevOps technology stack

| DevOps area | Tools |
|---|---|
| Source control | Git, GitHub |
| CI/CD automation | Jenkins |
| Containerization | Docker |
| Image registry | Amazon ECR |
| Orchestration | Kubernetes, AWS EKS |
| Deployment | Helm |
| Infrastructure as Code | Terraform |
| Security scanning | Trivy |
| Monitoring | Prometheus, Grafana |
| Application | Python, Flask, PostgreSQL |
| Cloud platform | AWS |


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

Terraform provisions the AWS infrastructure, while Jenkins automates application testing, security scanning, image publishing, and Kubernetes deployment.

## CI/CD pipeline



Jenkins automates the delivery workflow:



1. Checkout application source code from GitHub.
2. Configure AWS credentials and connect to the EKS cluster.
3. Build the Docker image.
4. Run automated tests using Pytest.
5. Scan the source filesystem using Trivy.
6. Scan the Docker image using Trivy.
7. Push the versioned image to Amazon ECR.
8. Deploy the application to AWS EKS using Helm.
9. Verify the Kubernetes rollout and application readiness.

The pipeline is defined in the repository's `Jenkinsfile`. AWS configuration currently runs before the build and test stages, so AWS connectivity is required for the complete pipeline.



The pipeline is defined in the repository Jenkinsfile.

## Kubernetes deployment on EKS



AWS EKS is the primary Kubernetes deployment environment for MediFlow.



- Terraform provisions AWS infrastructure and the EKS cluster.

- Docker packages the Flask application.

- Amazon ECR stores container images.

- Kubernetes manages application workloads.

- Helm manages application deployments.

- AWS Load Balancer integration exposes the application.

- Amazon RDS provides PostgreSQL database services.



See the [AWS EKS deployment guide](docs/AWS_EKS_DEPLOYMENT.md).



## Infrastructure provisioning with Terraform

Terraform manages the AWS infrastructure required by MediFlow.

The infrastructure includes:

- Amazon VPC with public application subnets and private database subnets.
- Amazon EKS cluster: `mediflow-eks`.
- EKS worker node group: `mediflow-workers`.
- Amazon ECR container image repository.
- Private Amazon RDS PostgreSQL database.
- EKS cluster and worker node IAM roles.
- OIDC provider and IRSA permissions for the AWS Load Balancer Controller.

Infrastructure configuration is maintained in the `terraform/` directory.

See the [AWS EKS deployment guide](docs/AWS_EKS_DEPLOYMENT.md) for initialization, planning, provisioning and deployment instructions.

The Helm chart supports an in-cluster PostgreSQL StatefulSet when PostgreSQL is explicitly enabled. Its AWS values disable that database and configure the application to use Amazon RDS instead. The default chart values expect an external database unless PostgreSQL is enabled.


## Monitoring and observability



Prometheus collects application metrics, while Grafana displays monitoring dashboards.



- Application health endpoints: `/live` and `/ready`.

- Application metrics endpoint: `/metrics`.

- Dashboard metrics include application availability and aggregate counts.

- Patient names and personal records are not exposed in these metrics.



See the [Prometheus and Grafana guide](docs/MONITORING.md).

## Application features



- Patient registration and management.

- Doctor and staff management.

- Appointment scheduling.

- Role-based access control.

- Billing, invoices, and payment tracking.

- Service catalogue and GST management.



## DevOps implementation screenshots

The key DevOps components demonstrated in this project:

### Jenkins CI/CD pipeline

[![Jenkins CI/CD](docs/screenshots/11-jenkins-cicd-pipeline.png)](docs/screenshots/11-jenkins-cicd-pipeline.png)

### Kubernetes deployment on AWS EKS

[![EKS deployment](docs/screenshots/12-eks-deployment.png)](docs/screenshots/12-eks-deployment.png)

### Prometheus and Grafana monitoring

[![Grafana dashboard](docs/screenshots/13-grafana-monitoring-dashboard.png)](docs/screenshots/13-grafana-monitoring-dashboard.png)

## Run locally with Docker Compose

Docker Compose provides a straightforward way to build and run MediFlow locally with PostgreSQL.

**Prerequisites:** Docker Engine and the Docker Compose plugin.

```bash
git clone https://github.com/nikhilyede/mediflow-hospital-management.git
cd mediflow-hospital-management

cp .env.example .env
```

Configure unique application and database secrets in `.env`, then start the application:

```bash
docker compose up --build -d
docker compose ps
```

Open the application at:

http://127.0.0.1:8001

Create the initial administrator account:

```bash
docker compose exec app flask --app run.py create-admin
```

Useful commands:

```bash
docker compose logs -f app
docker compose restart app
docker compose down
```

Docker Compose preserves database data in its named volume when using `docker compose down`. Avoid `docker compose down -v` unless you intentionally want to delete that data.

See the [Docker deployment guide](docs/DOCKER.md) for complete instructions.

## Initial MediFlow administrator account

The MediFlow administrator is an application account stored in the application's database. It is separate from your AWS IAM identity and your Kubernetes access.

MediFlow does not create a default administrator account and does not ship with default login credentials. After deploying the application and configuring its database, create the first administrator interactively.

For AWS EKS, run:

```bash
kubectl exec -it -n default deploy/mediflow -- flask --app run.py create-admin
```

Enter an administrator username and a password of at least 12 characters when prompted, then confirm the password. Password input is hidden. The application stores a password hash rather than the plaintext password, and duplicate usernames are rejected.

Create an administrator separately for each environment because each environment has its own database. Keep the credentials in a secure password manager. Do not put passwords in source code, README files, shell scripts, or Git.

The MediFlow administrator can manage staff accounts and reset other staff members' passwords. An administrator changes their own password through the **Change password** page.

**Important:** Creating a MediFlow administrator does not grant AWS permissions, change the EKS API IP allowlist, or give someone access to run `kubectl`. Those permissions are managed separately through AWS IAM and Kubernetes access controls.

See the [AWS EKS deployment guide](docs/AWS_EKS_DEPLOYMENT.md), [Access control guide](docs/ACCESS_CONTROL.md), and the Docker, local setup, and Minikube guides for environment-specific instructions.

## Application screenshots

| Application feature | Screenshot |
|---|---|
| Login | ![Application screenshot](docs/screenshots/01-login-page.png) |
| Dashboard | ![Application screenshot](docs/screenshots/02-dashboard.png) |
| Patient management | ![Application screenshot](docs/screenshots/03-patient-registration.png) |
| Doctor management | ![Application screenshot](docs/screenshots/04-doctors-management.png) |
| Appointment scheduling | ![Application screenshot](docs/screenshots/05-appointment-scheduling.png) |
| Staff accounts | ![Application screenshot](docs/screenshots/06-staff-accounts.png) |
| Billing and invoices | ![Application screenshot](docs/screenshots/07-billing-create-invoice.png) |
| Invoice register and payments | ![Application screenshot](docs/screenshots/08-billing-invoice-register-and-payments.png) |
| Service catalogue | ![Application screenshot](docs/screenshots/09-service-price-catalogue.png) |
| Service catalogue list | ![Application screenshot](docs/screenshots/10-service-price-catalogue-list.png) |

## Deployment documentation



- [AWS EKS deployment](docs/AWS_EKS_DEPLOYMENT.md)

- [AWS cleanup](docs/AWS_CLEANUP.md)

- [Jenkins CI/CD](docs/JENKINS.md)

- [Prometheus and Grafana](docs/MONITORING.md)

- [Architecture](docs/ARCHITECTURE.md)

- [Security](docs/SECURITY.md)
- [Access control](docs/ACCESS_CONTROL.md)

- [Backup and restore](docs/BACKUP_RESTORE.md)



## Other setup guides



AWS EKS is the primary deployment walkthrough. Alternative environments are documented separately:



- [Docker Compose](docs/DOCKER.md)

- [Local Python development](docs/LOCAL_SETUP.md)

- [Kubernetes with Minikube](docs/KUBERNETES.md)



## Important notes



- This is an educational DevOps portfolio project, not a production-certified healthcare platform.

- The documented AWS deployment is a learning environment, not a highly available production system.

- The application endpoint currently uses HTTP; HTTPS requires a domain and TLS certificate.

- Review AWS costs and follow the cleanup guide when finished.

- Never commit credentials, `.env` files, Terraform state, or sensitive configuration.



## Author



**Nikhil Yede**



[GitHub](https://github.com/nikhilyede) | [LinkedIn](https://www.linkedin.com/in/nikhil-yede/)
