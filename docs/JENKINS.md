# Jenkins CI/CD and Trivy

## Pipeline stages

The Jenkins pipeline performs the following steps:

1. Checks out the repository.
2. Builds a versioned Docker image.
3. Runs the automated pytest suite inside that image.
4. Scans the repository filesystem with Trivy.
5. Scans the built Docker image with Trivy.
6. Loads the image into the selected Minikube profile.
7. Verifies the existing Kubernetes application secret.
8. Deploys the image using Helm.
9. Waits for rollout and checks the application readiness endpoint.

The pipeline fails when Trivy reports HIGH or CRITICAL vulnerabilities
under the configured scan policy.

## Pipeline implementation details

- Docker builds a versioned image tagged with the Jenkins build number and
  also updates the local `ci` tag.
- Pytest runs inside the versioned image built by that pipeline.
- Both Trivy scans check HIGH and CRITICAL findings and use
  `--ignore-unfixed`.
- Kubernetes node readiness is checked before deployment.
- The versioned image is loaded from the Docker daemon into the selected
  Minikube profile and verified before Helm deployment.
- Helm uses `--reuse-values` so existing release configuration is retained
  while the pipeline updates the image repository, tag, and pull policy.
- The health stage temporarily forwards local port `18081` to application
  port `8000` and checks `/ready`. The port-forward process is stopped
  when the stage finishes.
- Concurrent pipeline builds are disabled, and Jenkins retains the latest
  10 builds.

The pipeline does not seed demo records, copy database contents between
environments, or intentionally replace the existing PostgreSQL PVC.

## Agent requirements

Configure a dedicated Linux Jenkins agent with this label:

`linux-docker-minikube`

The agent needs:

- Git
- Docker CLI and access to a Docker daemon
- Trivy
- Minikube
- kubectl
- Helm
- curl
- Python 3

The agent must have permission to access its Docker daemon and selected
Minikube profile. Do not use a shared, untrusted agent with unrestricted
Docker socket access.

## Machine-specific Jenkins environment

Do not put personal laptop paths in the Jenkinsfile.

Configure these environment variables in Jenkins global properties or
on the relevant Jenkins agent:

- `KUBECONFIG`: path to that machine's Kubernetes kubeconfig.
- `MINIKUBE_HOME`: path to that machine's Minikube home directory.

For the current Lenovo/WSL setup, retain these values in Jenkins configuration:

```text
KUBECONFIG=/var/lib/jenkins/.kube/config
MINIKUBE_HOME=/home/nikhil/.minikube
```

On another laptop, use that machine's actual paths. Do not copy another
person's kubeconfig, client certificates, private keys, or cluster credentials.

The Jenkinsfile currently selects the Minikube profile named `minikube`.
If a different profile is used, update `MINIKUBE_PROFILE` in the Jenkinsfile
or configure the pipeline for that profile.

The Jenkins agent must be able to read the kubeconfig and access the
selected Minikube profile and its image cache. Configure permissions for
the Jenkins service account on that machine; do not broadly open private
directories to all users.

## Kubernetes prerequisites

Before the pipeline runs, the target cluster must already have:

- A running Minikube cluster.
- The `mediflow` namespace.
- The Helm chart and required Kubernetes resources.
- The existing `mediflow-secrets` Kubernetes Secret with keys:
  `secret-key`, `postgres-password`, and `grafana-password`.
- Persistent storage configured for PostgreSQL.

The pipeline verifies the existing secret and does not print or replace
its values. Create unique secrets locally on each machine. Never commit
secret values to Git.

The existing PostgreSQL PVC and data must be preserved during application
deployments. Do not delete PVCs or run destructive volume cleanup commands.

## Running on another laptop

A developer who only needs the application can use Docker Compose; Jenkins,
Minikube, Helm, and Trivy are not required.

To reproduce the full CI/CD demonstration, install and configure the
agent prerequisites, create that machine's Kubernetes secrets and cluster,
configure the two environment variables above, and use the required
Jenkins agent label.

A successful pipeline on one laptop does not mean another laptop's
cluster or database has been provisioned automatically.

## Security note

A Jenkins agent with access to `/var/run/docker.sock` can generally obtain
host-level control. Use a dedicated local lab machine or isolated VM,
restrict who can modify the Jenkinsfile, and protect Jenkins credentials
and Kubernetes access.

## Troubleshooting

- Minikube status fails: verify `MINIKUBE_HOME`, `KUBECONFIG`, profile name,
  and Jenkins service-account permissions.
- Image load fails: verify Jenkins can access the selected Minikube image cache.
- ImagePullBackOff: verify the loaded image tag matches the Helm deployment tag.
- Secret validation fails: create the required secret keys in the target namespace.
- Trivy fails: inspect the findings and update vulnerable packages or base images.
  Do not disable scanning just to obtain a successful build.
