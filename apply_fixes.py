#!/usr/bin/env python3
"""Run from the repo root.
  python3 apply_fixes.py pipeline YOUR_DOCKERHUB_USERNAME
  python3 apply_fixes.py monitoring
"""
import re
import sys
from pathlib import Path


def swap(path, old, new):
    p = Path(path)
    text = p.read_text()
    if (new and new in text) or (not new and old not in text):
        print(f"already done: {path}")
        return
    if old not in text:
        sys.exit(f"STOP: expected text not found in {path}:\n{old}")
    p.write_text(text.replace(old, new, 1))
    print(f"updated: {path}")


def pipeline(user):
    if not re.fullmatch(r"[a-z0-9]+([._-][a-z0-9]+)*", user):
        sys.exit("STOP: give your lowercase Docker Hub username")
    j = "Jenkinsfile"
    swap(j, "defaultValue: 'yourdockerhubuser'", f"defaultValue: '{user}'")
    swap(j, '        IMAGE_TAG = "${BUILD_NUMBER}"\n',
         '        IMAGE_TAG = "${BUILD_NUMBER}"\n        DOCKERHUB_USER = "${params.DOCKERHUB_USER}"\n')
    swap(j, "                checkout scm\n",
         "                script {\n                    def scmInfo = checkout scm\n"
         "                    env.GIT_BRANCH = scmInfo.GIT_BRANCH\n                }\n")
    swap(j, "                    mkdir -p reports\n",
         "                    mkdir -p reports\n"
         "                    docker run --rm -v \"$PWD/reports:/r\" busybox:1.36 sh -c 'rm -rf /r/*.xml /r/screenshots'\n")
    # Put the real image names in the YAML before applying it
    swap(j, "                    kubectl apply -f k8s/app/\n",
         "                    git checkout -- k8s/app\n"
         "                    for service in catalog inventory orders gateway; do\n"
         "                        sed -i \"s|image: yourdockerhubuser/devops-lab-$service:latest|image: $DOCKERHUB_USER/devops-lab-$service:$IMAGE_TAG|\" \"k8s/app/$service.yaml\"\n"
         "                    done\n"
         "                    kubectl apply -f k8s/app/\n")
    swap(j, "                    for service in catalog inventory orders gateway; do\n"
            "                        kubectl set image \"deployment/$service\" \"$service=$DOCKERHUB_USER/devops-lab-$service:$IMAGE_TAG\" -n devops-lab\n"
            "                    done\n", "")
    # Cleanup removes app images from every build, not only the latest one
    text = Path(j).read_text()
    pattern = r"                    for service in catalog inventory orders gateway; do\n                        for tag in .*?\n                        done\n                    done\n"
    new = "                    docker images --format '{{.Repository}}:{{.Tag}}' | grep \"^$DOCKERHUB_USER/devops-lab-\" | xargs -r docker image rm -f\n"
    if new not in text:
        text, n = re.subn(pattern, lambda m: new, text, flags=re.S)
        if n != 1:
            sys.exit("STOP: cleanup block not found in Jenkinsfile")
        Path(j).write_text(text)

    for name in ("catalog", "inventory", "orders", "gateway"):
        f = f"k8s/app/{name}.yaml"
        swap(f, "  replicas: 1\n",
             "  replicas: 1\n  strategy:\n    type: RollingUpdate\n    rollingUpdate:\n      maxSurge: 1\n      maxUnavailable: 0\n")
        swap(f, "          imagePullPolicy: Always\n",
             "          imagePullPolicy: Always\n          lifecycle:\n            preStop:\n              exec:\n                command: [\"sleep\", \"5\"]\n")
    swap("k8s/app/postgres.yaml", "  replicas: 1\n", "  replicas: 1\n  strategy:\n    type: Recreate\n")
    swap("k8s/app/gateway.yaml", "      targetPort: http\n  type: ClusterIP",
         "      targetPort: http\n      nodePort: 30080\n  type: NodePort")

    t = Path("tests/unit/test_services.py")
    if "create_gateway_app" not in t.read_text():
        body = t.read_text().replace(
            "import pytest\n", "import pytest\nimport requests\n", 1
        ).replace(
            "from services.catalog.app", "from services.gateway.app import create_app as create_gateway_app\nfrom services.catalog.app", 1)
        body += '''

def test_gateway_is_healthy():
    client = create_gateway_app().test_client()
    assert client.get("/healthz").status_code == 200


def test_gateway_reports_catalog_outage():
    client = create_gateway_app().test_client()
    with patch("services.gateway.app.requests.get", side_effect=requests.ConnectionError):
        assert client.get("/api/products").status_code == 503
'''
        t.write_text(body)
        print("updated: unit tests")


def monitoring():
    f = "k8s/monitoring/prometheus-config.yaml"
    old = """      - job_name: minishop
        metrics_path: /metrics
        static_configs:
          - targets:
              - catalog:8001
              - inventory:8002
              - orders:8003
              - gateway:8000
"""
    new = r"""      - job_name: minishop
        metrics_path: /metrics
        kubernetes_sd_configs:
          - role: pod
            namespaces:
              names: [devops-lab]
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
            action: keep
            regex: "true"
          - source_labels: [__address__, __meta_kubernetes_pod_annotation_prometheus_io_port]
            regex: ([^:]+)(?::\d+)?;(\d+)
            replacement: $1:$2
            target_label: __address__
          - source_labels: [__meta_kubernetes_pod_name]
            target_label: pod
"""
    swap(f, old, new)
    swap("k8s/monitoring/prometheus.yaml", 'resources: ["nodes", "nodes/proxy"]', 'resources: ["nodes", "nodes/proxy", "pods"]')
    d = Path("k8s/monitoring/grafana-dashboard.yaml")
    d.write_text(d.read_text().replace("[5m]", "[1m]"))
    swap("Jenkinsfile", "                    kubectl apply -f k8s/monitoring/\n",
         "                    kubectl apply -f k8s/monitoring/\n"
         "                    kubectl rollout restart deployment/prometheus deployment/grafana -n devops-lab\n")


if len(sys.argv) == 3 and sys.argv[1] == "pipeline":
    pipeline(sys.argv[2])
elif len(sys.argv) == 2 and sys.argv[1] == "monitoring":
    monitoring()
else:
    sys.exit(__doc__)#!/usr/bin/env python3
"""Run from the repo root.
  python3 apply_fixes.py pipeline YOUR_DOCKERHUB_USERNAME
  python3 apply_fixes.py monitoring
"""
import re
import sys
from pathlib import Path


def swap(path, old, new):
    p = Path(path)
    text = p.read_text()
    if (new and new in text) or (not new and old not in text):
        print(f"already done: {path}")
        return
    if old not in text:
        sys.exit(f"STOP: expected text not found in {path}:\n{old}")
    p.write_text(text.replace(old, new, 1))
    print(f"updated: {path}")


def pipeline(user):
    if not re.fullmatch(r"[a-z0-9]+([._-][a-z0-9]+)*", user):
        sys.exit("STOP: give your lowercase Docker Hub username")
    j = "Jenkinsfile"
    swap(j, "defaultValue: 'yourdockerhubuser'", f"defaultValue: '{user}'")
    swap(j, '        IMAGE_TAG = "${BUILD_NUMBER}"\n',
         '        IMAGE_TAG = "${BUILD_NUMBER}"\n        DOCKERHUB_USER = "${params.DOCKERHUB_USER}"\n')
    swap(j, "                checkout scm\n",
         "                script {\n                    def scmInfo = checkout scm\n"
         "                    env.GIT_BRANCH = scmInfo.GIT_BRANCH\n                }\n")
    swap(j, "                    mkdir -p reports\n",
         "                    mkdir -p reports\n"
         "                    docker run --rm -v \"$PWD/reports:/r\" busybox:1.36 sh -c 'rm -rf /r/*.xml /r/screenshots'\n")
    # Put the real image names in the YAML before applying it
    swap(j, "                    kubectl apply -f k8s/app/\n",
         "                    git checkout -- k8s/app\n"
         "                    for service in catalog inventory orders gateway; do\n"
         "                        sed -i \"s|image: yourdockerhubuser/devops-lab-$service:latest|image: $DOCKERHUB_USER/devops-lab-$service:$IMAGE_TAG|\" \"k8s/app/$service.yaml\"\n"
         "                    done\n"
         "                    kubectl apply -f k8s/app/\n")
    swap(j, "                    for service in catalog inventory orders gateway; do\n"
            "                        kubectl set image \"deployment/$service\" \"$service=$DOCKERHUB_USER/devops-lab-$service:$IMAGE_TAG\" -n devops-lab\n"
            "                    done\n", "")
    # Cleanup removes app images from every build, not only the latest one
    text = Path(j).read_text()
    pattern = r"                    for service in catalog inventory orders gateway; do\n                        for tag in .*?\n                        done\n                    done\n"
    new = "                    docker images --format '{{.Repository}}:{{.Tag}}' | grep \"^$DOCKERHUB_USER/devops-lab-\" | xargs -r docker image rm -f\n"
    if new not in text:
        text, n = re.subn(pattern, lambda m: new, text, flags=re.S)
        if n != 1:
            sys.exit("STOP: cleanup block not found in Jenkinsfile")
        Path(j).write_text(text)

    for name in ("catalog", "inventory", "orders", "gateway"):
        f = f"k8s/app/{name}.yaml"
        swap(f, "  replicas: 1\n",
             "  replicas: 1\n  strategy:\n    type: RollingUpdate\n    rollingUpdate:\n      maxSurge: 1\n      maxUnavailable: 0\n")
        swap(f, "          imagePullPolicy: Always\n",
             "          imagePullPolicy: Always\n          lifecycle:\n            preStop:\n              exec:\n                command: [\"sleep\", \"5\"]\n")
    swap("k8s/app/postgres.yaml", "  replicas: 1\n", "  replicas: 1\n  strategy:\n    type: Recreate\n")
    swap("k8s/app/gateway.yaml", "      targetPort: http\n  type: ClusterIP",
         "      targetPort: http\n      nodePort: 30080\n  type: NodePort")

    t = Path("tests/unit/test_services.py")
    if "create_gateway_app" not in t.read_text():
        body = t.read_text().replace(
            "import pytest\n", "import pytest\nimport requests\n", 1
        ).replace(
            "from services.catalog.app", "from services.gateway.app import create_app as create_gateway_app\nfrom services.catalog.app", 1)
        body += '''

def test_gateway_is_healthy():
    client = create_gateway_app().test_client()
    assert client.get("/healthz").status_code == 200


def test_gateway_reports_catalog_outage():
    client = create_gateway_app().test_client()
    with patch("services.gateway.app.requests.get", side_effect=requests.ConnectionError):
        assert client.get("/api/products").status_code == 503
'''
        t.write_text(body)
        print("updated: unit tests")


def monitoring():
    f = "k8s/monitoring/prometheus-config.yaml"
    old = """      - job_name: minishop
        metrics_path: /metrics
        static_configs:
          - targets:
              - catalog:8001
              - inventory:8002
              - orders:8003
              - gateway:8000
"""
    new = r"""      - job_name: minishop
        metrics_path: /metrics
        kubernetes_sd_configs:
          - role: pod
            namespaces:
              names: [devops-lab]
        relabel_configs:
          - source_labels: [__meta_kubernetes_pod_annotation_prometheus_io_scrape]
            action: keep
            regex: "true"
          - source_labels: [__address__, __meta_kubernetes_pod_annotation_prometheus_io_port]
            regex: ([^:]+)(?::\d+)?;(\d+)
            replacement: $1:$2
            target_label: __address__
          - source_labels: [__meta_kubernetes_pod_name]
            target_label: pod
"""
    swap(f, old, new)
    swap("k8s/monitoring/prometheus.yaml", 'resources: ["nodes", "nodes/proxy"]', 'resources: ["nodes", "nodes/proxy", "pods"]')
    d = Path("k8s/monitoring/grafana-dashboard.yaml")
    d.write_text(d.read_text().replace("[5m]", "[1m]"))
    swap("Jenkinsfile", "                    kubectl apply -f k8s/monitoring/\n",
         "                    kubectl apply -f k8s/monitoring/\n"
         "                    kubectl rollout restart deployment/prometheus deployment/grafana -n devops-lab\n")


if len(sys.argv) == 3 and sys.argv[1] == "pipeline":
    pipeline(sys.argv[2])
elif len(sys.argv) == 2 and sys.argv[1] == "monitoring":
    monitoring()
else:
    sys.exit(__doc__)
