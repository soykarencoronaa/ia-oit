from fastapi.testclient import TestClient

from app import main

client = TestClient(main.app)


def test_health_keeps_rds_unverified():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["rds"] == "Sin verificar"


def test_proxy_rejects_missing_lab_token(monkeypatch):
    monkeypatch.setenv("LAB_ACCESS_TOKEN", "expected")
    response = client.get("/api/vehicles/1/commands")
    assert response.status_code == 401


def test_voice_endpoint_rejects_wrong_media_type_before_provider(monkeypatch):
    monkeypatch.setenv("LAB_ACCESS_TOKEN", "test-token")
    monkeypatch.setattr(main, "get_active_commands", lambda vehicle_id: [])
    response = client.post("/voice/interpret", headers={"X-Lab-Token": "test-token"}, data={"vehicle_id": "1", "duration_ms": "500", "provider": "gemini"}, files={"audio": ("x.txt", b"not audio", "text/plain")})
    assert response.status_code == 415


def test_operational_writes_disabled_by_default(monkeypatch):
    monkeypatch.setenv("LAB_ACCESS_TOKEN", "test-token")
    monkeypatch.delenv("ALLOW_API_COMMANDS", raising=False)
    response = client.post("/api/vehicles/1/state", headers={"X-Lab-Token": "test-token"}, json={"id_comando": 12, "conectado": True, "origen": "TEST"})
    assert response.status_code == 423
