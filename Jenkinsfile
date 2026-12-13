pipeline {
    agent { label 'linux-docker-minikube' }

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        IMAGE_NAME = 'mediflow'
        K8S_NAMESPACE = 'mediflow'
        KUBECONFIG = '/var/lib/jenkins/.kube/config'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Install dependencies and test') {
            steps {
                sh '''
                    docker run --rm \
                      -v "$WORKSPACE:/workspace" \
                      -w /workspace \
                      python:3.12-slim \
                      sh -c "pip install --no-cache-dir -r requirements.txt pytest && python -m pytest -q -p no:cacheprovider"
                '''
            }
        }

        stage('Build Docker image') {
            steps {
                sh '''
                    docker build --pull \
                      -t ${IMAGE_NAME}:${BUILD_NUMBER} \
                      -t ${IMAGE_NAME}:ci .
                '''
            }
        }

        stage('Trivy filesystem scan') {
            steps {
                sh '''
                    trivy fs \
                      --exit-code 1 \
                      --severity HIGH,CRITICAL \
                      --ignore-unfixed .
                '''
            }
        }

        stage('Trivy image scan') {
            steps {
                sh '''
                    trivy image \
                      --exit-code 1 \
                      --severity HIGH,CRITICAL \
                      --ignore-unfixed \
                      ${IMAGE_NAME}:${BUILD_NUMBER}
                '''
            }
        }

        stage('Deploy to Minikube') {
            steps {
                sh '''
                    set -eu

                    echo "Checking Minikube..."
                    minikube status

                    echo "Checking existing Kubernetes secret..."
                    kubectl get secret mediflow-secrets \
                      -n ${K8S_NAMESPACE} \
                      -o json | python3 -c '
import json, sys
keys = set(json.load(sys.stdin).get("data", {}))
required = {"secret-key", "postgres-password", "grafana-password"}
missing = required - keys
if missing:
    print("Missing required secret keys:", ", ".join(sorted(missing)))
    sys.exit(1)
print("Existing application secrets verified; no changes made.")
'

                    echo "Loading versioned image..."
                    minikube image load ${IMAGE_NAME}:${BUILD_NUMBER}

                    echo "Deploying with Helm..."
                    helm upgrade --install mediflow ./helm/mediflow \
                      --namespace ${K8S_NAMESPACE} \
                      --reuse-values \
                      --set image.repository=${IMAGE_NAME} \
                      --set image.tag=${BUILD_NUMBER} \
                      --set image.pullPolicy=IfNotPresent \
                      --wait \
                      --timeout 5m

                    echo "Waiting for application rollout..."
                    kubectl rollout status deployment/mediflow \
                      -n ${K8S_NAMESPACE} \
                      --timeout=180s
                '''
            }
        }

        stage('Health verification') {
            steps {
                sh '''
                    set -eu

                    kubectl port-forward \
                      -n ${K8S_NAMESPACE} \
                      deployment/mediflow 18081:8000 \
                      >/tmp/mediflow-ci-port-forward.log 2>&1 &

                    PF_PID=$!
                    trap 'kill "$PF_PID" 2>/dev/null || true' EXIT

                    for attempt in $(seq 1 30); do
                        if curl -fsS http://127.0.0.1:18081/ready; then
                            echo
                            echo "MediFlow health verification successful."
                            exit 0
                        fi
                        sleep 2
                    done

                    cat /tmp/mediflow-ci-port-forward.log
                    echo "Health verification failed."
                    exit 1
                '''
            }
        }
    }

    post {
        success {
            echo 'MediFlow CI/CD pipeline completed successfully.'
        }
        failure {
            echo 'Pipeline failed. Review the failed stage before retrying.'
        }
    }
}
