# MediFlow — Hospital Management & Billing

MediFlow is a web-based hospital management and billing application built with Python Flask and SQLAlchemy. It supports SQLite for local development and PostgreSQL for Docker Compose and Kubernetes deployments.

This project also demonstrates practical Cloud and DevOps technologies, including Docker, Kubernetes, Helm, Jenkins, Trivy, Prometheus, and Grafana.

> **Important:** This is an educational portfolio project. Use fictional records only. Do not enter real patient information or use it for clinical decisions. It is not a certified healthcare or billing system.

## Choose your setup

MediFlow has three independent runtime environments. Choose the one that matches what you want to do; their databases are not shared or automatically synchronized.

| Setup | Application | Database | Data storage |
|---|---|---|---|
| Python local development | Flask development server (`127.0.0.1:5001`) | SQLite | `instance/mediflow.db` |
| Docker Compose (recommended) | Container (`127.0.0.1:8001`) | PostgreSQL 16 | Compose named volume `postgres_data` |
| Kubernetes / Minikube | Kubernetes deployment (accessed with port-forward) | PostgreSQL 16 StatefulSet | Its own persistent volume claim (PVC) |

**Important data-separation rule:** The SQLite database, Compose PostgreSQL database, and Kubernetes PostgreSQL database are three separate data stores. Creating or changing patients, appointments, invoices, users, or payments in one environment does not update the others. Cloning or pulling the Git repository copies application code, not database records. Jenkins builds and deploys the application; it does not copy or synchronize database contents.

If you want to keep using records already entered in one environment, continue using that same environment and its existing database storage. Do not seed, initialize, delete volumes, or recreate PVCs as a way to move between setups. See [Backup and Restore](docs/BACKUP_RESTORE.md) before intentionally moving database data.

## Architecture

### AWS application flow

```text
Users -> AWS Application Load Balancer -> Amazon EKS -> MediFlow Flask Application -> Amazon RDS PostgreSQL

CI/CD: GitHub -> Jenkins -> Pytest -> Trivy -> Docker Build -> Amazon ECR -> Helm -> EKS

Monitoring: MediFlow /metrics -> Prometheus -> Grafana
```

Terraform provisions the AWS infrastructure. Jenkins builds, tests, scans, publishes, and deploys the application. Prometheus and Grafana provide application monitoring.

## 1. What can MediFlow do?

- Manage patients, doctors, and appointments.
- Create invoices and record full or partial payments.
- Manage services, prices, and GST rates.
- View dashboard summaries and outstanding balances.
- Manage application users and their permissions.
- Monitor application health and metrics.

## 2. What do you need?

For the recommended installation:

- Git
- Docker Desktop with WSL 2 (Windows), or Docker Engine and Docker Compose (Linux).
- An internet connection.

Check your installations:

```bash
git --version
docker --version
docker compose version
```

## 3. Install and start MediFlow (recommended)

Docker Compose starts the application and PostgreSQL database together.

### Step 1 — Download the project

```bash
git clone https://github.com/nikhilyede/mediflow-hospital-management.git
cd mediflow-hospital-management
```

### Step 2 — Configure the application

Create your environment file:

```bash
cp .env.example .env
```

Open it:

```bash
nano .env
```

Set strong, unique values for `SECRET_KEY` and `POSTGRES_PASSWORD`.

If you plan to use Grafana, also set a strong `GRAFANA_PASSWORD`.

Save and exit Nano with `Ctrl + O`, Enter, then `Ctrl + X`.

**Never upload your `.env` file or passwords to GitHub.**

### Step 3 — Start MediFlow

```bash
docker compose up --build -d
```

Check that the containers are running:

```bash
docker compose ps
```

If you need to inspect application logs:

```bash
docker compose logs app
```

### Step 4 — Open the application

Open your browser:

**http://127.0.0.1:8001**

You should see the MediFlow login page.

## 4. Create your administrator account

MediFlow does not come with a default username or password. You create your own administrator account.

For a new Docker installation, run:

```bash
docker compose exec app flask --app run.py create-admin
```

The terminal asks you to enter:

1. A username.
2. A password.
3. The password again for confirmation.

Choose a password containing at least 12 characters. Your password will not appear on the screen while you type. This is normal.

After successful creation, return to:

**http://127.0.0.1:8001**

Log in using the username and password you just created.

**Already have an administrator account?** Do not create another one. Use your existing credentials. The application cannot display or recover an existing password.

### Optional: Add sample data

For a demonstration installation, you can add fictional sample doctor records:

```bash
docker compose exec app flask --app run.py seed-demo
```

This step is optional. It adds four fictional doctors when matching
names do not already exist. It does not reset existing records, but it
does add records to the database used by the application. Run it only
in a fresh or demonstration environment, not in a database you want
to keep unchanged.

## 5. Explore the application

After logging in, the available sections depend on your user role.

| Section | What it does |
|---|---|
| Dashboard | Shows application summaries |
| Patients | Registers and manages patient records |
| Doctors | Manages doctor information |
| Appointments | Schedules and updates appointments |
| Billing | Creates invoices and records payments |
| Services | Manages service prices and GST |
| Administration | Manages application users and roles |

## 6. User roles

MediFlow includes four roles:

| Role | Main access |
|---|---|
| Admin | User administration and overall management |
| Receptionist | Patient, doctor, and appointment operations |
| Doctor | Permitted clinical and appointment functions |
| Billing | Invoices and payments |

Permissions are enforced by the application, not just by hiding navigation options.

See [Access Control](docs/ACCESS_CONTROL.md) for details.

## 7. Stop, restart, and update

Stop the application:

```bash
docker compose down
```

This stops the containers but preserves the PostgreSQL data volume.

Start it again:

```bash
docker compose up -d
```

View logs:

```bash
docker compose logs -f app
```

Press `Ctrl + C` to stop following the logs.

**Important:** Avoid `docker compose down -v`. The `-v` option removes associated volumes and can delete your database data.

Before updating an existing installation, back up its database and review the release changes.

## 8. Run without Docker (Python development)

This option is for developers who want to work directly with Flask.

You need Python 3.12 or newer.

Create and activate a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Initialize the local database:

```bash
flask --app run.py init-db
```

Create an administrator for a new local database:

```bash
flask --app run.py create-admin
```

Start the application:

```bash
python run.py
```

Open:

**http://127.0.0.1:5001**

This development setup uses SQLite at `instance/mediflow.db` by default. It is separate from both PostgreSQL databases: Docker Compose has its own named volume, and Kubernetes has its own PostgreSQL StatefulSet PVC. Data is not copied between these environments.

See [Local Setup Guide](docs/LOCAL_SETUP.md).

## 9. Run automated tests

Run the test suite:

```bash
python -m pytest -q
```

The tests use a temporary SQLite database and do not reset your normal local development database.

## 10. AWS EKS deployment

MediFlow is deployed to Amazon EKS using Terraform, Amazon ECR, Helm, and Amazon RDS PostgreSQL.

### Connect to the AWS cluster

```bash
aws sts get-caller-identity
aws eks update-kubeconfig --region us-east-1 --name mediflow-eks
kubectl get nodes
kubectl get pods -n default
```

If the connection times out, check your current public IP and the EKS cluster API allowlist. Your ISP public IP can change. Allow only your current IP with a `/32` CIDR; never open the cluster API to `0.0.0.0/0`.

### Check the application

```bash
kubectl get deployment,service,ingress -n default
kubectl get pods -n default
kubectl get secret mediflow-secrets -n default
helm list -n default
```

The AWS Helm configuration is in `helm/mediflow/values-aws.yaml`. It uses Amazon RDS for PostgreSQL and the existing Kubernetes Secret `mediflow-secrets` for sensitive configuration.

For deployment instructions and infrastructure details, see [AWS EKS Deployment](docs/AWS_EKS_DEPLOYMENT.md). The local Minikube guide is available in [Kubernetes Deployment](docs/KUBERNETES.md).

## 11. Jenkins CI/CD and Trivy

Jenkins automates the application delivery pipeline. The pipeline is defined in the repository `Jenkinsfile` and uses the configured AWS credentials stored in Jenkins Credentials.

Pipeline stages:

1. Check out the source code from GitHub.
2. Configure AWS access and connect to the EKS cluster.
3. Build the Docker image.
4. Run the Pytest test suite.
5. Scan the filesystem and image with Trivy for HIGH and CRITICAL vulnerabilities.
6. Push the versioned image to Amazon ECR.
7. Deploy the image to Amazon EKS using Helm.
8. Verify the rollout and application readiness endpoint.

Jenkins deploys application updates to existing infrastructure. Terraform is managed separately and is not run by the application pipeline. See [Jenkins CI/CD Guide](docs/JENKINS.md).

## 12. Prometheus and Grafana monitoring

The Kubernetes monitoring manifests are in `k8s/monitoring/`. Prometheus scrapes the MediFlow `/metrics` endpoint, and Grafana displays the application overview dashboard.

Check monitoring resources:

```bash
kubectl get pods -n monitoring
kubectl get services -n monitoring
```

Open Prometheus locally:

```bash
kubectl port-forward -n monitoring svc/prometheus 9090:9090
```

Open Grafana in a second terminal:

```bash
kubectl port-forward -n monitoring svc/grafana 3000:3000
```

Visit `http://localhost:9090` for Prometheus or `http://localhost:3000` for Grafana. Grafana credentials are stored in the Kubernetes Secret `grafana-admin`; do not commit passwords to Git.

The current Prometheus and Grafana deployments use temporary `emptyDir` storage. Their stored monitoring history can be lost if their pods are recreated. Application metrics are aggregate operational counts, not patient-level records. See [Monitoring Guide](docs/MONITORING.md).

## 13. Health endpoints

MediFlow provides the following endpoints for health checks and monitoring:

| Endpoint | Purpose |
|---|---|
| `/live` | Application liveness |
| `/ready` | Application readiness |
| `/health` | Health information |
| `/metrics` | Prometheus metrics |
| `/api/summary` | Authenticated application summary |

## 14. Troubleshooting

**Docker is not running**

Check Docker:

```bash
docker info
```

Start Docker Desktop or Docker Engine if necessary.

**The application page does not open**

Check container status:

```bash
docker compose ps
```

Check application logs:

```bash
docker compose logs app
```

Confirm you are visiting `http://127.0.0.1:8001`.

**I cannot log in**

For a new database, create the first administrator using the command in Section 4. For an existing database, use its existing administrator credentials. Passwords cannot be displayed by the application.

**Database errors**

Inspect both application and database logs:

```bash
docker compose logs app
docker compose logs db
```

Do not delete database volumes as a first troubleshooting step. Back up important data before attempting recovery.

## 15. Project documentation

Detailed technical guides:

- [Architecture](docs/ARCHITECTURE.md)
- [AWS EKS Deployment](docs/AWS_EKS_DEPLOYMENT.md)
- [AWS Cleanup and Cost Control](docs/AWS_CLEANUP.md)
- [Local Setup](docs/LOCAL_SETUP.md)
- [Docker Deployment](docs/DOCKER.md)
- [Local Kubernetes (Minikube)](docs/KUBERNETES.md)
- [Jenkins CI/CD](docs/JENKINS.md)
- [Monitoring](docs/MONITORING.md)
- [Access Control](docs/ACCESS_CONTROL.md)
- [Backup and Restore](docs/BACKUP_RESTORE.md)
- [Security](docs/SECURITY.md)
- [Changelog](CHANGELOG.md)

## Project screenshots

These screenshots demonstrate the application, AWS EKS deployment, Jenkins pipeline, and Grafana monitoring. All displayed records use fictional demo data.

| Area | Screenshot |
|---|---|
| Login | ![MediFlow login](docs/screenshots/01-login-page.png) |
| Dashboard | ![MediFlow dashboard](docs/screenshots/02-dashboard.png) |
| Patient registration | ![Patient registration](docs/screenshots/03-patient-registration.png) |
| Doctor management | ![Doctor management](docs/screenshots/04-doctors-management.png) |
| Appointment scheduling | ![Appointment scheduling](docs/screenshots/05-appointment-scheduling.png) |
| Staff accounts | ![Staff accounts](docs/screenshots/06-staff-accounts.png) |
| Invoice creation | ![Invoice creation](docs/screenshots/07-billing-create-invoice.png) |
| Invoice register and payments | ![Invoice register and payments](docs/screenshots/08-billing-invoice-register-and-payments.png) |
| Service price catalogue | ![Service price catalogue](docs/screenshots/09-service-price-catalogue.png) |
| Service catalogue list | ![Service catalogue list](docs/screenshots/10-service-price-catalogue-list.png) |
| Jenkins CI/CD | ![Jenkins pipeline](docs/screenshots/11-jenkins-cicd-pipeline.png) |
| AWS EKS deployment | ![EKS deployment](docs/screenshots/12-eks-deployment.png) |
| Grafana monitoring | ![Grafana dashboard](docs/screenshots/13-grafana-monitoring-dashboard.png) |

## 16. Current limitations

MediFlow is a portfolio and learning application, not a production healthcare platform.

It does not provide healthcare compliance certification, a comprehensive audit trail, a formal database migration framework, automated database backups, or email/SMS integration.

SQLite, Docker PostgreSQL, and Kubernetes PostgreSQL are separate databases. Data is not automatically transferred between them.

---

## Source code

GitHub: https://github.com/nikhilyede/mediflow-hospital-management
