from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.app.config import get_settings
from backend.app.adapters.base import TargetStatus
from backend.app.database import Base, get_db
from backend.app.main import app
from backend.app.models import Deployment, SecurityRule


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setattr(get_settings(), "git_repository_allowlist", "https://github.com/acme/sample")
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    def override_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


def deployment_payload() -> dict[str, str]:
    return {
        "project_name": "sample",
        "repository_url": "https://github.com/acme/sample",
        "branch": "main",
        "deployment_mode": "public",
        "target": "aws_ec2",
    }


def test_deployment_creation_persists_record(client: TestClient) -> None:
    created = client.post("/api/deployments", json=deployment_payload())

    assert created.status_code == 201
    deployment = created.json()
    assert deployment["status"] == "queued"
    assert deployment["image_tag"].startswith("bridgeops:")
    assert client.get(f"/api/deployments/{deployment['id']}").json()["id"] == deployment["id"]
    assert len(client.get("/api/deployments").json()) == 1


def test_invalid_mode_target_pair_is_rejected(client: TestClient) -> None:
    payload = deployment_payload() | {"deployment_mode": "hybrid", "target": "aws_ec2"}

    assert client.post("/api/deployments", json=payload).status_code == 422


def test_unconfigured_jenkins_trigger_is_failed_not_reported_success(client: TestClient) -> None:
    created = client.post("/api/deployments", json=deployment_payload()).json()

    response = client.post(f"/api/deployments/{created['id']}/trigger")

    assert response.status_code == 503
    assert client.get(f"/api/deployments/{created['id']}").json()["status"] == "failed"


def test_unready_target_is_rejected_before_jenkins_trigger(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    created = client.post("/api/deployments", json=deployment_payload()).json()
    monkeypatch.setattr(
        "backend.app.services.deployment_service.EC2Target.health",
        lambda _self: TargetStatus("aws_ec2", "AWS EC2", "public cloud", True, "unavailable", detail="Instance stopped"),
    )
    monkeypatch.setattr(
        "backend.app.routers.deployments.trigger_job",
        lambda *_args, **_kwargs: pytest.fail("Jenkins should not be triggered for an unready target"),
    )

    response = client.post(f"/api/deployments/{created['id']}/trigger")

    assert response.status_code == 503
    assert "not ready" in response.json()["detail"]
    assert client.get(f"/api/deployments/{created['id']}").json()["status"] == "failed"


def test_ssh_from_all_addresses_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/security/rules",
        json={
            "target": "aws_ec2",
            "name": "unsafe ssh",
            "protocol": "tcp",
            "port": 22,
            "source_cidr": "0.0.0.0/0",
        },
    )

    assert response.status_code == 422


def test_security_rule_crud(client: TestClient) -> None:
    rule = {
        "target": "aws_ec2",
        "name": "web",
        "protocol": "tcp",
        "port": 80,
        "source_cidr": "203.0.113.0/24",
        "description": "web access",
        "enabled": True,
    }
    created = client.post("/api/security/rules", json=rule)
    assert created.status_code == 201
    rule_id = created.json()["id"]
    changed = rule | {"port": 8080}
    assert client.put(f"/api/security/rules/{rule_id}", json=changed).json()["port"] == 8080
    assert client.delete(f"/api/security/rules/{rule_id}").status_code == 204
    assert client.get("/api/security/rules").json() == []


def test_broad_access_apply_requires_confirmation(client: TestClient) -> None:
    created = client.post(
        "/api/security/rules",
        json={
            "target": "aws_ec2",
            "name": "public web",
            "protocol": "tcp",
            "port": 80,
            "source_cidr": "0.0.0.0/0",
        },
    ).json()

    response = client.post(f"/api/security/rules/{created['id']}/apply", json={"confirm_public_access": False})

    assert response.status_code == 400
    assert "confirmation" in response.json()["detail"]


def test_apply_and_delete_reconcile_exact_rule(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    created = client.post(
        "/api/security/rules",
        json={
            "target": "aws_ec2",
            "name": "web",
            "protocol": "tcp",
            "port": 80,
            "source_cidr": "203.0.113.0/24",
        },
    ).json()
    calls = []

    class FakeTarget:
        def apply(self, rule):
            calls.append(("apply", rule.copy()))
            return "applied"

        def revoke(self, rule):
            calls.append(("revoke", rule.copy()))
            return "removed"

    monkeypatch.setattr("backend.app.services.security_service._target", lambda _rule: FakeTarget())
    apply_url = f"/api/security/rules/{created['id']}/apply"
    apply_payload = {"confirm_public_access": True}
    assert client.post(apply_url, json=apply_payload).json()["status"] == "success"
    assert client.post(apply_url, json=apply_payload).json()["status"] == "success"
    assert len([call for call in calls if call[0] == "apply"]) == 1
    assert client.delete(f"/api/security/rules/{created['id']}").status_code == 204
    assert [call[0] for call in calls] == ["apply", "revoke"]


def test_internal_callback_requires_token_and_updates_status(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    deployment = client.post("/api/deployments", json=deployment_payload()).json()
    settings = get_settings()
    monkeypatch.setattr(settings, "jenkins_callback_token", "test-token")
    monkeypatch.setattr(settings, "jenkins_url", "http://jenkins.local")
    callback_url = f"/api/internal/deployments/{deployment['id']}/events"

    rejected = client.post(callback_url, json={"status": "running"})
    accepted = client.post(
        callback_url,
        json={"status": "running", "target_result": {"aws_ec2": {"status": "running"}}},
        headers={"X-BridgeOps-Token": "test-token"},
    )

    assert rejected.status_code == 401
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "running"