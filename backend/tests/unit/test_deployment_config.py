from pathlib import Path
import yaml

ROOT=Path(__file__).resolve().parents[3]

def test_compose_private_services_and_independent_workers():
    data=yaml.safe_load((ROOT/"docker-compose.yml").read_text())
    services=data["services"]
    assert {"postgres","valkey","migration","backend","worker","dispatcher","frontend"} <= services.keys()
    for s in services.values():
        assert all(p.startswith("127.0.0.1:") for p in s.get("ports",[]))
    assert services["backend"]["depends_on"]["migration"]["condition"]=="service_completed_successfully"

def test_k8s_local_only():
    docs=[doc for path in (ROOT/"deployment/k8s").glob("*.yml")
          for doc in yaml.safe_load_all(path.read_text())]
    assert all(d["kind"]!="Secret" for d in docs)
    assert all(d["spec"].get("type","ClusterIP")=="ClusterIP" for d in docs if d["kind"]=="Service")
    assert {"backend","worker","dispatcher","frontend"}<={d["metadata"]["name"] for d in docs if d["kind"]=="Deployment"}
    assert any(d["kind"]=="CronJob" and d["spec"]["concurrencyPolicy"]=="Forbid" for d in docs)
