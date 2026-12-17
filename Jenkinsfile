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
                    echo "========== PIPELINE AWS DIAGNOSTICS =========="
                    echo "USER=$(whoami)"
                    echo "HOME=$HOME"
                    echo "PATH=$PATH"
                    command -v aws
                    aws --version
                    env | grep -E "^(AWS_|HOME=|PATH=|HTTP_PROXY=|HTTPS_PROXY=|ALL_PROXY=)" | sed -E "s/(AWS_ACCESS_KEY_ID|AWS_SECRET_ACCESS_KEY|AWS_SESSION_TOKEN)=.*/\\1=[REDACTED]/"
                    echo "========== IMDS CHECK =========="
                    TOKEN=$(curl --noproxy "*" -sS --connect-timeout 3 -X PUT -H "X-aws-ec2-metadata-token-ttl-seconds: 60" http://169.254.169.254/latest/api/token || true)
                    if [ -n "$TOKEN" ]; then
                        echo "IMDS_TOKEN_OK"
                        curl --noproxy "*" -sS --connect-timeout 3 -o /dev/null -w "ROLE_ENDPOINT_HTTP=%{http_code}\\n" -H "X-aws-ec2-metadata-token: $TOKEN" http://169.254.169.254/latest/meta-data/iam/security-credentials/mediflow-jenkins-ec2-role
                    else
                        echo "IMDS_TOKEN_FAILED"
                    fi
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

                    kubectl get secret mediflow-secrets -n "$K8S_NAMESPACE"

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
