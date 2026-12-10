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
    }
    stages {
        stage('Checkout') {
            steps { checkout scm }
        }
        stage('Install dependencies and test') {
            steps {
                sh '''
                    python3 -m venv .venv-ci
                    . .venv-ci/bin/activate
                    python -m pip install --upgrade pip
                    pip install -r requirements.txt
                    python -m pytest -q
                '''
            }
        }
        stage('Build container') {
            steps {
                sh 'docker build --pull -t ${IMAGE_NAME}:${BUILD_NUMBER} -t ${IMAGE_NAME}:ci .'
            }
        }
        stage('Trivy filesystem scan') {
            steps {
                sh 'trivy fs --exit-code 1 --severity HIGH,CRITICAL --ignore-unfixed .'
            }
        }
        stage('Trivy image scan') {
            steps {
                sh 'trivy image --exit-code 1 --severity HIGH,CRITICAL --ignore-unfixed ${IMAGE_NAME}:${BUILD_NUMBER}'
            }
        }
        stage('Deploy to local Minikube') {
            when { branch 'main' }
            steps {
                withCredentials([
                    string(credentialsId: 'mediflow-secret-key', variable: 'MEDIFLOW_SECRET_KEY'),
                    string(credentialsId: 'mediflow-postgres-password', variable: 'MEDIFLOW_POSTGRES_PASSWORD'),
                    string(credentialsId: 'mediflow-grafana-password', variable: 'MEDIFLOW_GRAFANA_PASSWORD')
                ]) {
                    sh '''
                        minikube status
                        kubectl create namespace ${K8S_NAMESPACE} --dry-run=client -o yaml | kubectl apply -f -
                        kubectl create secret generic mediflow-secrets \
                          --namespace ${K8S_NAMESPACE} \
                          --from-literal=secret-key="$MEDIFLOW_SECRET_KEY" \
                          --from-literal=postgres-password="$MEDIFLOW_POSTGRES_PASSWORD" \
                          --from-literal=grafana-password="$MEDIFLOW_GRAFANA_PASSWORD" \
                          --dry-run=client -o yaml | kubectl apply -f -
                        minikube image load ${IMAGE_NAME}:${BUILD_NUMBER}
                        helm upgrade --install mediflow ./helm/mediflow \
                          --namespace ${K8S_NAMESPACE} \
                          --set image.repository=${IMAGE_NAME} \
                          --set image.tag=${BUILD_NUMBER} \
                          --wait --timeout 5m
                    '''
                }
            }
        }
    }
    post {
        always {
            sh 'docker image prune -f || true'
            sh 'rm -rf .venv-ci || true'
        }
        success { echo 'MediFlow pipeline completed successfully.' }
        failure { echo 'Pipeline failed. Review the stage logs before deploying.' }
    }
}
