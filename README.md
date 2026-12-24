# Mini Shop: DevOps Microservices Lab

A deliberately small online shop used to demonstrate a CI/CD workflow and Kubernetes operations. The browser-facing gateway calls the catalog and order services; orders reserve stock through the inventory service and are stored in PostgreSQL.

## Architecture

```text
Browser / Selenium
       |
       v
Gateway (Flask) ---> Catalog (Flask) ---> PostgreSQL
       |                    ^
       v                    |
Orders (Flask) ---> Inventory (Flask) ---> PostgreSQL
```

Services expose `/healthz`, `/readyz` (where a database is required), and Prometheus metrics at `/metrics`. PostgreSQL initializes its schema and sample data from `database/init.sql`.

## Repository contents

- `services/`: gateway, catalog, inventory, and order services.
- `app_common/`: shared PostgreSQL and HTTP metrics helpers.
- `tests/unit/`, `tests/functional/`: pytest unit tests and Selenium browser workflow tests.
- `docker-compose.ci.yml`: disposable local/CI test environment.
- `Jenkinsfile`: checkout, image build, unit/functional tests, Docker Hub push, Kubernetes deploy, and opt-in cleanup.
- `k8s/`: application, persistent storage, HPA, Prometheus, Grafana, and kube-state-metrics resources.
- `load/`: Locust load test and a Windows PowerShell runner.

## Run and test locally

Requirements: Docker with the Compose v2 plugin. Set a throwaway local database password in the current PowerShell session, then run these commands from this directory:

```powershell
$env:MINISHOP_DB_PASSWORD = Read-Host "Choose a local database password"
New-Item -ItemType Directory -Force reports | Out-Null
docker compose -f docker-compose.ci.yml build
docker compose -f docker-compose.ci.yml run --rm unit-tests
docker compose -f docker-compose.ci.yml up -d db catalog inventory orders gateway selenium
docker compose -f docker-compose.ci.yml run --rm functional-tests
docker compose -f docker-compose.ci.yml down --volumes --rmi local
```

Open `http://localhost:8000` while the Compose services are running. Unit and functional test reports are written under `reports/`; Selenium failures also save screenshots in `reports/screenshots/`.

## Jenkins and Docker Hub

Create a Jenkins Pipeline job pointing at this repository. The Jenkinsfile enables the GitHub push trigger; configure the repository webhook to post push events to the Jenkins GitHub webhook endpoint. Install the Git, GitHub, Pipeline, Docker Pipeline, and JUnit plugins. The Jenkins agent must have Docker Engine + Compose v2, `kubectl`, and a configured Minikube context available to the Jenkins user.

Create a Jenkins username/password credential with ID `dockerhub` (Docker Hub username and access token) and a Jenkins **Secret text** credential with ID `minishop-db-password`. Set the job parameter `DOCKERHUB_USER` to the Docker Hub username and make the corresponding Docker Hub repositories public so Kubernetes can pull the images without a registry secret. Ensure the Jenkins user can access Docker and the Minikube cluster. The pipeline prints repository, branch, and checkout status, publishes JUnit results, and archives Selenium screenshots.

The pipeline deploys by default. Its `CLEANUP_AFTER_RUN` parameter defaults to `false` so the app and monitoring remain available for your checks. If selected, cleanup waits two minutes and deletes the lab namespace and this build's local app image tags. The disposable Compose stack is always stopped after tests.

## Deploy and operate on Minikube

The Kubernetes manifests are configured for a single-node Minikube cluster. Set `MINISHOP_DB_PASSWORD` in Jenkins and create/update the `postgres-credentials` secret as shown in the deployment commands; never commit the secret value. For a manual deployment, create the secret with `kubectl create secret generic postgres-credentials --from-literal=DB_PASSWORD="$MINISHOP_DB_PASSWORD" --from-literal=POSTGRES_PASSWORD="$MINISHOP_DB_PASSWORD" -n devops-lab`. The PV uses Minikube node-local storage at `/data/devops-lab-postgres`; it is not production storage. Keep Docker Hub repositories public or add an image-pull secret for private repositories.

```bash
minikube start
minikube addons enable metrics-server
kubectl apply -f k8s/namespace.yaml
kubectl create configmap database-init --from-file=001-init.sql=database/init.sql -n devops-lab --dry-run=client -o yaml | kubectl apply -f -
kubectl create secret generic postgres-credentials --from-literal=DB_PASSWORD="$MINISHOP_DB_PASSWORD" --from-literal=POSTGRES_PASSWORD="$MINISHOP_DB_PASSWORD" -n devops-lab --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f k8s/app/
kubectl apply -f k8s/monitoring/
kubectl set image deployment/catalog catalog=YOUR_DOCKERHUB_USER/devops-lab-catalog:latest -n devops-lab
kubectl set image deployment/inventory inventory=YOUR_DOCKERHUB_USER/devops-lab-inventory:latest -n devops-lab
kubectl set image deployment/orders orders=YOUR_DOCKERHUB_USER/devops-lab-orders:latest -n devops-lab
kubectl set image deployment/gateway gateway=YOUR_DOCKERHUB_USER/devops-lab-gateway:latest -n devops-lab
kubectl rollout status deployment --all -n devops-lab
kubectl port-forward service/gateway 8000:8000 -n devops-lab
```

The `kubectl set image` commands are also performed by Jenkins using the build-number tag. For a local deploy, build and push the four service images first. Open `http://localhost:8000` after starting the port-forward.

### Scaling, recovery, monitoring, and load

```bash
kubectl get hpa,pods -n devops-lab
kubectl delete pod -n devops-lab -l app=orders
kubectl rollout status deployment/orders -n devops-lab
kubectl port-forward service/prometheus 9090:9090 -n devops-lab
kubectl port-forward service/grafana 3000:3000 -n devops-lab
```

Grafana's provisioned dashboard is **Mini Shop / Kubernetes and Application**. The development Grafana login is `admin` / `admin`; change it before exposing Grafana beyond localhost. To generate load from Windows, obtain the gateway URL (for example, `http://127.0.0.1:8000` when port-forwarded), then run:

```powershell
.\load\run-load.ps1 -HostUrl http://127.0.0.1:8000 -Users 40 -SpawnRate 5 -RunTime 2m
```

Locust results are generated at the selected run location. Observe HPA and Grafana while load runs, and record your own baseline/scaled results and screenshots for the report. Scaling requires the Minikube metrics-server add-on and may take a few minutes.

Install the Locust dependency before using the Windows runner with `pip install -r requirements-dev.txt`. When removing the lab manually, delete the `devops-lab` namespace, the `devops-lab-prometheus` and `devops-lab-kube-state-metrics` ClusterRoleBindings/ClusterRoles, and the cluster-scoped `devops-lab-postgres-pv`; the Minikube node-local data directory is retained by the PV reclaim policy.

## Scope note

This repository prepares the application, test suite, automation pipeline, and deployable manifests. AWS EC2 provisioning, Jenkins installation/security, GitHub repository creation and webhook setup, Docker Hub account/repository creation, Minikube installation, and running the experiments/report screenshots are intentionally left for the student.
