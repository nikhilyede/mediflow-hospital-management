pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        AWS_DEFAULT_REGION = 'us-east-1'
        AWS_REGION = 'us-east-1'
        AWS_ACCOUNT_ID = '441627938502'
        ECR_REPOSITORY = 'mediflow'
        ECR_REGISTRY = '441627938502.dkr.ecr.us-east-1.amazonaws.com'
        IMAGE_NAME = '441627938502.dkr.ecr.us-east-1.amazonaws.com/mediflow'
        EKS_CLUSTER = 'mediflow-eks'
        K8S_NAMESPACE = 'default'
        KUBECONFIG = "${WORKSPACE}/.kube/config"
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Configure AWS and EKS') {
            steps {
                sh '''
                    set -eu
                    unset HTTP_PROXY HTTPS_PROXY ALL_PROXY http_proxy https_proxy all_proxy
                    mkdir -p "$(dirname "$KUBECONFIG")"
                    chmod 700 "$(dirname "$KUBECONFIG")"
                    echo "========== AWS IDENTITY =========="
                    aws sts get-caller-identity
                    aws eks update-kubeconfig \
                      --region "$AWS_DEFAULT_REGION" \
                      --name "$EKS_CLUSTER" \
                      --kubeconfig "$KUBECONFIG"
                    kubectl get pods -n "$K8S_NAMESPACE"
                '''
            }
        }

        stage('Build Docker image') {
            steps {
                sh '''
                    docker build --pull --no-cache \
                      -t "${IMAGE_NAME}:${BUILD_NUMBER}" .
                '''
            }
        }

        stage('Run automated tests') {
            steps {
                sh '''
                    docker run --rm \
                      --entrypoint python \
                      "${IMAGE_NAME}:${BUILD_NUMBER}" \
                      -m pytest -q -p no:cacheprovider
                '''
            }
        }

        stage('Trivy filesystem scan') {
            steps {
                sh '''
                    trivy fs --exit-code 1 \
                      --severity HIGH,CRITICAL --ignore-unfixed .
                '''
            }
        }

        stage('Trivy image scan') {
            steps {
                sh '''
                    trivy image --exit-code 1 \
                      --severity HIGH,CRITICAL --ignore-unfixed \
                      "${IMAGE_NAME}:${BUILD_NUMBER}"
                '''
            }
        }

        stage('Push image to Amazon ECR') {
            steps {
                sh '''
                    set -eu
                    aws ecr get-login-password --region "$AWS_DEFAULT_REGION" \
                      | docker login --username AWS --password-stdin "$ECR_REGISTRY"
                    docker push "${IMAGE_NAME}:${BUILD_NUMBER}"
                '''
            }
        }

        stage('Provision Kubernetes secrets') {
            steps {
                sh '''
                    set -eu
                    python3 - <<'PYTHON'
import base64
import json
import subprocess

def aws_secret(secret_id):
    result = subprocess.run(
        ["aws", "secretsmanager", "get-secret-value",
         "--region", "us-east-1",
         "--secret-id", secret_id,
         "--query", "SecretString",
         "--output", "text"],
        check=True, capture_output=True, text=True
    )
    value = result.stdout.strip()
    if not value or value == "None":
        raise RuntimeError("AWS returned an empty secret.")
    return value

rds_result = subprocess.run(
    ["aws", "rds", "describe-db-instances",
     "--db-instance-identifier", "mediflow-postgres",
     "--query", "DBInstances[0].MasterUserSecret.SecretArn",
     "--output", "text"],
    check=True, capture_output=True, text=True
)

rds_arn = rds_result.stdout.strip()
if not rds_arn or rds_arn == "None":
    raise RuntimeError("RDS-managed secret ARN was not found.")

app_key = aws_secret("mediflow/app-secret-key")
rds_data = json.loads(aws_secret(rds_arn))
db_password = rds_data.get("password")

if not db_password:
    raise RuntimeError("RDS secret does not contain a password.")

def b64(value):
    return base64.b64encode(value.encode("utf-8")).decode("ascii")

manifest = chr(10).join([
    "apiVersion: v1",
    "kind: Secret",
    "metadata:",
    "  name: mediflow-secrets",
    "  namespace: default",
    "type: Opaque",
    "data:",
    "  secret-key: " + b64(app_key),
    "  postgres-password: " + b64(db_password),
    ""
])

subprocess.run(
    ["kubectl", "apply", "-f", "-"],
    input=manifest, check=True, text=True
)

print("Kubernetes deployment secrets provisioned successfully.")
PYTHON
                '''
            }
        }

        stage('Deploy to Amazon EKS') {
            steps {
                sh '''
                    set -eu
                    RDS_ENDPOINT=$(aws rds describe-db-instances \
                      --db-instance-identifier mediflow-postgres \
                      --query 'DBInstances[0].Endpoint.Address' \
                      --output text)

                    test -n "$RDS_ENDPOINT"
                    test "$RDS_ENDPOINT" != "None"


                    helm upgrade --install mediflow ./helm/mediflow \
                      --namespace "$K8S_NAMESPACE" \
                      -f ./helm/mediflow/values-aws.yaml \
                      --set image.repository="$IMAGE_NAME" \
                      --set image.tag="$BUILD_NUMBER" \
                      --set image.pullPolicy=IfNotPresent \
                      --set-string database.host="$RDS_ENDPOINT" \
                      --wait --timeout 5m

                    kubectl rollout status deployment/mediflow \
                      -n "$K8S_NAMESPACE" --timeout=180s
                '''
            }
        }

        stage('Health verification') {
            steps {
                sh '''
                    set -eu
                    kubectl port-forward \
                      -n "$K8S_NAMESPACE" \
                      deployment/mediflow 18081:8000 \
                      >/tmp/mediflow-ci-port-forward.log 2>&1 &

                    PF_PID=$!
                    trap 'kill "$PF_PID" 2>/dev/null || true' EXIT

                    for attempt in $(seq 1 30); do
                        if curl -fsS http://127.0.0.1:18081/ready; then
                            echo
                            echo "MediFlow EKS health verification successful."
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
            echo 'MediFlow AWS EKS CI/CD pipeline completed successfully.'
        }
        failure {
            echo 'Pipeline failed. Review the failed stage before retrying.'
        }
    }
}
