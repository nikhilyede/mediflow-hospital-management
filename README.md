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

MediFlow uses Flask and SQLAlchemy across all setups. Each deployment connects to its own SQLite or PostgreSQL database. Jenkins automates testing and Kubernetes deployment.

```mermaid
flowchart TB
    U[Users / Browser] --> APP[Flask Application]
    APP --> AUTH[Authentication and RBAC]
    APP --> DATA[SQLAlchemy Data Layer]
    DATA --> SQLITE[(Local development<br/>SQLite)]
    DATA --> COMPOSE[(Docker Compose<br/>PostgreSQL 16)]
    DATA --> K8SDB[(Kubernetes / Minikube<br/>PostgreSQL 16)]
    NOTE[Three independent environments<br/>No automatic data synchronization]
    NOTE -.-> SQLITE
    NOTE -.-> COMPOSE
    NOTE -.-> K8SDB
    G[GitHub] --> J[Jenkins Pipeline]
    J --> T[Pytest]
    T --> D[Docker Image Build]
    D --> V[Trivy Security Scans]
    V --> H[Helm Deployment]
    H --> K[Minikube Kubernetes]
    K --> APP
    APP --> M["/metrics"]
    M --> P[Prometheus]
    P --> GF[Grafana Dashboard]
```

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

## 10. Kubernetes and Helm deployment

MediFlow can also run on a local Kubernetes cluster using Minikube.

You need Docker, Minikube, kubectl, and Helm.

The deployment process includes:

1. Starting Minikube.
2. Creating the Kubernetes namespace and required Secret.
3. Building and loading the application image.
4. Deploying PostgreSQL.
5. Deploying MediFlow.
6. Checking application readiness.

Follow the complete instructions in [Kubernetes Deployment Guide](docs/KUBERNETES.md).

If you use WSL without a standalone `kubectl` command, Minikube provides one:

```bash
minikube kubectl -- get pods -n mediflow
```

Raw Kubernetes manifests and Helm are alternative deployment methods. Follow one method at a time as explained in the deployment guide.

## 11. Jenkins CI/CD and Trivy

The Jenkins pipeline automates:

1. Source code checkout.
2. Docker image build.
3. Automated tests.
4. Trivy filesystem scan.
5. Trivy Docker image scan.
6. Image loading into Minikube.
7. Helm deployment.
8. Kubernetes rollout and readiness checks.

Jenkins requires a configured agent with Docker, Trivy, Minikube, kubectl, Helm, and access to the target cluster. The Kubernetes namespace and required Secret must already exist.

See [Jenkins CI/CD Guide](docs/JENKINS.md).

## 12. Prometheus and Grafana monitoring

MediFlow provides application metrics that can be collected by Prometheus and displayed in Grafana.

To start monitoring with Docker Compose, first configure `GRAFANA_PASSWORD` in `.env`, then run:

```bash
docker compose --profile monitoring up --build -d
```

Open these services:

| Service | Address |
|---|---|
| MediFlow | http://127.0.0.1:8001 |
| Prometheus | http://127.0.0.1:9090 |
| Grafana | http://127.0.0.1:3000 |

Grafana username: `admin`

Grafana password: the value configured in `.env`.

See [Monitoring Guide](docs/MONITORING.md) for Docker and Kubernetes instructions.

The application metrics contain aggregate counts and health information, not patient names or payment details.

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
- [Local Setup](docs/LOCAL_SETUP.md)
- [Docker Deployment](docs/DOCKER.md)
- [Kubernetes and Helm](docs/KUBERNETES.md)
- [Jenkins CI/CD](docs/JENKINS.md)
- [Monitoring](docs/MONITORING.md)
- [Access Control](docs/ACCESS_CONTROL.md)
- [Backup and Restore](docs/BACKUP_RESTORE.md)
- [Security](docs/SECURITY.md)
- [Changelog](CHANGELOG.md)

## Project screenshots

The screenshots below demonstrate MediFlow's application features, Jenkins CI/CD pipeline, Kubernetes deployment, and Grafana monitoring.

All records displayed in these screenshots use fictional demo data created for portfolio demonstration. No real patient or staff records are included.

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
| Jenkins CI/CD | ![Jenkins CI/CD pipeline](docs/screenshots/10-jenkins-cicd-pipeline.png) |
| Kubernetes and Minikube | ![Kubernetes Minikube resources](docs/screenshots/11-kubernetes-minikube-resources.png) |
| Grafana monitoring | ![Grafana monitoring dashboard](docs/screenshots/12-grafana-monitoring-dashboard.png) |

## 16. Current limitations

MediFlow is a portfolio and learning application, not a production healthcare platform.

It does not provide healthcare compliance certification, a comprehensive audit trail, a formal database migration framework, automated database backups, or email/SMS integration.

SQLite, Docker PostgreSQL, and Kubernetes PostgreSQL are separate databases. Data is not automatically transferred between them.

---

## Source code

GitHub: https://github.com/nikhilyede/mediflow-hospital-management
