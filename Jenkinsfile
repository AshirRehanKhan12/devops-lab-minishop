pipeline {
    agent any
    options {
        skipDefaultCheckout(true)
        timestamps()
        disableConcurrentBuilds()
    }
    triggers {
        githubPush()
    }
    parameters {
        string(name: 'DOCKERHUB_USER', defaultValue: 'ashirrehan1', description: 'Docker Hub username / image namespace')
        booleanParam(name: 'CLEANUP_AFTER_RUN', defaultValue: false, description: 'After a two-minute verification window, remove the lab namespace and this build’s local app image tags')
    }
    environment {
        IMAGE_TAG = "${BUILD_NUMBER}"
        DOCKERHUB_USER = "${params.DOCKERHUB_USER}"
        COMPOSE_FILE = 'docker-compose.ci.yml'
        MINISHOP_DB_PASSWORD = credentials('minishop-db-password')
    }
    stages {
        stage('Checkout') {
            steps {
                script {
                    def scmInfo = checkout scm
                    env.GIT_BRANCH = scmInfo.GIT_BRANCH
                }
                sh '''
                    repository=$(git config --get remote.origin.url || printf 'unknown')
                    branch=$(git branch --show-current)
                    if [ -z "$branch" ]; then
                        branch="${BRANCH_NAME:-${GIT_BRANCH:-detached HEAD}}"
                    fi
                    echo "Repository: $repository"
                    echo "Branch: $branch"
                    git status --short --branch
                    test -f Jenkinsfile
                '''
            }
        }
        stage('Build Images') {
            steps {
                sh '''
                    mkdir -p reports
                    docker run --rm -v "$PWD/reports:/r" busybox:1.36 sh -c 'rm -rf /r/*.xml /r/screenshots'
                    docker compose -f "$COMPOSE_FILE" build catalog inventory orders gateway unit-tests functional-tests
                '''
            }
        }
        stage('Unit Tests') {
            steps {
                sh 'docker compose -f "$COMPOSE_FILE" run --rm unit-tests'
            }
        }
        stage('Functional Tests') {
            steps {
                sh '''
                    docker compose -f "$COMPOSE_FILE" up -d db catalog inventory orders gateway selenium
                    docker compose -f "$COMPOSE_FILE" run --rm functional-tests
                '''
            }
        }
        stage('Push Docker Hub Images') {
            steps {
                script {
                    if (!(params.DOCKERHUB_USER ==~ /[a-z0-9]+([._-][a-z0-9]+)*/)) {
                        error('DOCKERHUB_USER must be a valid lowercase Docker Hub namespace.')
                    }
                    docker.withRegistry('https://index.docker.io/v1/', 'dockerhub') {
                        ['catalog', 'inventory', 'orders', 'gateway'].each { service ->
                            def image = docker.image("${params.DOCKERHUB_USER}/devops-lab-${service}:${env.IMAGE_TAG}")
                            image.push()
                            image.push('latest')
                        }
                    }
                }
            }
        }
        stage('Deploy to Minikube') {
            steps {
                sh '''
                    kubectl apply -f k8s/namespace.yaml
                    kubectl create configmap database-init --from-file=001-init.sql=database/init.sql -n devops-lab --dry-run=client -o yaml | kubectl apply -f -
                    kubectl create secret generic postgres-credentials --from-literal="DB_PASSWORD=$MINISHOP_DB_PASSWORD" --from-literal="POSTGRES_PASSWORD=$MINISHOP_DB_PASSWORD" -n devops-lab --dry-run=client -o yaml | kubectl apply -f -
                    git checkout -- k8s/app
                    for service in catalog inventory orders gateway; do
                        sed -i "s|image: yourdockerhubuser/devops-lab-$service:latest|image: $DOCKERHUB_USER/devops-lab-$service:$IMAGE_TAG|" "k8s/app/$service.yaml"
                    done
                    kubectl apply -f k8s/app/
                    kubectl apply -f k8s/monitoring/
                    kubectl rollout restart deployment/prometheus deployment/grafana -n devops-lab
                    for service in postgres catalog inventory orders gateway prometheus grafana kube-state-metrics; do
                        kubectl rollout status "deployment/$service" -n devops-lab --timeout=180s
                    done
                    kubectl get deployments,pods,services,hpa -n devops-lab
                '''
            }
        }
        stage('Optional Cleanup') {
            when {
                expression { return params.CLEANUP_AFTER_RUN }
            }
            steps {
                echo 'Waiting two minutes for application and monitoring verification.'
                sleep time: 2, unit: 'MINUTES'
                sh '''
                    kubectl delete namespace devops-lab --ignore-not-found=true --wait=true --timeout=180s
                    kubectl delete clusterrolebinding devops-lab-prometheus devops-lab-kube-state-metrics --ignore-not-found=true
                    kubectl delete clusterrole devops-lab-prometheus devops-lab-kube-state-metrics --ignore-not-found=true
                    kubectl delete persistentvolume devops-lab-postgres-pv --ignore-not-found=true --wait=true
                    docker images --format '{{.Repository}}:{{.Tag}}' | grep "^$DOCKERHUB_USER/devops-lab-" | xargs -r docker image rm -f
                '''
            }
        }
    }
    post {
        always {
            sh '''
                docker compose -f "$COMPOSE_FILE" down --volumes --rmi local --remove-orphans
                test_image="local/devops-lab-tests:$IMAGE_TAG"
                if docker image inspect "$test_image" >/dev/null 2>&1; then
                    docker image rm "$test_image"
                fi
            '''
            junit testResults: 'reports/*.xml', allowEmptyResults: true
            archiveArtifacts artifacts: 'reports/screenshots/**/*.png', allowEmptyArchive: true
        }
    }
}
