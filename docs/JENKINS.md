# Jenkins CI/CD and Trivy

## Pipeline stages

1. Checkout source from Git.
2. Create a clean Python virtual environment, install requirements, run pytest.
3. Build the Docker image with the Jenkins build number.
4. Scan the repository filesystem with Trivy.
5. Scan the built image with Trivy.
6. On `main`, load the image into Minikube and deploy/update the Helm release.

The pipeline fails when Trivy finds unfixed or fixed HIGH/CRITICAL findings according to the configured policy. Review findings; do not blindly suppress them. A real release process should add image signing, SBOM publishing, approval gates, and a rollback strategy.

## Jenkins agent prerequisites

Use a dedicated Linux lab agent labelled `linux-docker-minikube` with Python 3, Docker CLI/daemon access, Trivy, kubectl, Helm, and a working Minikube context. Jenkins must have permission to use the selected cluster.

Create Jenkins **Secret text** credentials with IDs:

- `mediflow-secret-key`
- `mediflow-postgres-password`
- `mediflow-grafana-password`

The Jenkinsfile creates/updates a Kubernetes Secret at deploy time. Do not put credential values in source control or build parameters.

## Important Docker socket warning

A Jenkins agent with access to `/var/run/docker.sock` can generally obtain host-level control. Do not run untrusted pull-request jobs on a privileged shared agent. Use a dedicated disposable/local lab VM, isolate credentials, and restrict who can modify the Jenkinsfile.

## Troubleshooting

- `minikube status` fails: start Minikube under the same OS user/context as the Jenkins agent.
- `ImagePullBackOff`: ensure `minikube image load` completed and Helm image tag matches the loaded tag.
- Secret not found: verify the two Jenkins credentials and namespace.
- Trivy failure: inspect output and update vulnerable base images/dependencies; do not disable the scan just to get a green build.
