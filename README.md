# MediFlow — End-to-End DevOps Project

MediFlow is an end-to-end DevOps portfolio project that demonstrates how a web application can be built, tested, security-scanned, containerized, deployed, and monitored using modern DevOps tools.

The primary deployment uses **Kubernetes on AWS EKS**, with Jenkins CI/CD, Terraform, Docker, Helm, Trivy, Prometheus, and Grafana.

> **Educational project:** Use fictional records only. Never enter real patient information or use this application for clinical decisions. It is not a certified healthcare or billing system.

## Quick navigation

- [📸 Project screenshots](#devops-implementation-screenshots)
- [CI/CD pipeline](#cicd-pipeline)
- [Kubernetes deployment on EKS](#kubernetes-deployment-on-eks)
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



The project demonstrates the complete application delivery lifecycle, from source code to a monitored Kubernetes deployment.



**GitHub → Jenkins → Pytest → Trivy → Docker → Amazon ECR → Helm → AWS EKS**



The deployed application connects to Amazon RDS PostgreSQL. Prometheus collects application metrics and Grafana provides monitoring dashboards.



## CI/CD pipeline



Jenkins automates the delivery workflow:



1. Checkout application source code from GitHub.

2. Build the Docker image.

3. Run automated tests using Pytest.

4. Scan source files and the container image using Trivy.

5. Push the versioned image to Amazon ECR.

6. Deploy the application to AWS EKS using Helm.

7. Verify Kubernetes rollout and application readiness.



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

## Initial administrator account

MediFlow does not create a default administrator account or ship with a default username or password. Create the administrator after deploying the application. The command prompts you to enter a username and password, then confirm the password. Passwords must contain at least 12 characters and are stored as secure password hashes.

For AWS EKS, run:

```bash
kubectl exec -it -n default deploy/mediflow -- flask --app run.py create-admin
```

Create an administrator separately for each environment because each environment uses its own database. The password cannot be retrieved from the database later; keep it in a secure password manager. See the Docker, local setup, and Kubernetes guides for the corresponding commands in those environments.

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

- The current AWS deployment is a learning environment, not a highly available production system.

- The application endpoint currently uses HTTP; HTTPS requires a domain and TLS certificate.

- Review AWS costs and follow the cleanup guide when finished.

- Never commit credentials, `.env` files, Terraform state, or sensitive configuration.



## Author



**Nikhil Yede**



[GitHub](https://github.com/nikhilyede) | [LinkedIn](https://www.linkedin.com/in/nikhil-yede/)
