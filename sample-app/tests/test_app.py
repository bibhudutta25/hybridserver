from app import create_app


def test_health_returns_ok() -> None:
    response = create_app().test_client().get("/health")

    assert response.status_code == 200
    assert response.json == {"status": "ok"}


def test_index_reports_version_and_environment(monkeypatch) -> None:
    monkeypatch.setenv("APP_VERSION", "test-release")
    monkeypatch.setenv("DEPLOYMENT_ENV", "test")

    response = create_app().test_client().get("/")

    assert response.status_code == 200
    assert response.json == {
        "app": "BridgeOps Sample",
        "version": "test-release",
        "environment": "test",
    }