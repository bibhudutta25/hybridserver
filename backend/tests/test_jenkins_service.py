from backend.app.config import Settings
from backend.app.services.jenkins_service import trigger_job


def test_trigger_job_handles_crumb_and_returns_queue_id(monkeypatch) -> None:
    captured = {}

    class Response:
        def __init__(self, status_code, payload=None, headers=None):
            self.status_code = status_code
            self._payload = payload or {}
            self.headers = headers or {}

        def json(self):
            return self._payload

        def raise_for_status(self):
            raise AssertionError(f"Unexpected HTTP status {self.status_code}")

    class Client:
        def __init__(self, **kwargs):
            captured["auth"] = kwargs["auth"]

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def get(self, url):
            captured["crumb_url"] = url
            return Response(200, {"crumbRequestField": "Jenkins-Crumb", "crumb": "crumb-value"})

        def post(self, url, params, headers):
            captured["url"] = url
            captured["params"] = params
            captured["headers"] = headers
            return Response(201, headers={"Location": "http://jenkins.local/queue/item/42/"})

    monkeypatch.setattr("backend.app.services.jenkins_service.httpx.Client", Client)
    settings = Settings(
        jenkins_url="http://jenkins.local",
        jenkins_job="folder/bridgeops-deploy",
        jenkins_user="api-user",
        jenkins_api_token="token-value",
        jenkins_callback_token="callback-value",
    )

    queue_id = trigger_job(settings, {"DEPLOYMENT_ID": "deployment-id"})

    assert queue_id == "42"
    assert captured["auth"] == ("api-user", "token-value")
    assert captured["url"] == "http://jenkins.local/job/folder/job/bridgeops-deploy/buildWithParameters"
    assert captured["headers"] == {"Jenkins-Crumb": "crumb-value"}
    assert captured["params"] == {"DEPLOYMENT_ID": "deployment-id"}


def test_trigger_requires_callback_authentication() -> None:
    settings = Settings(jenkins_url="http://jenkins.local", jenkins_user="api-user", jenkins_api_token="token-value")

    try:
        trigger_job(settings, {})
    except ValueError as error:
        assert "callback authentication" in str(error)
    else:
        raise AssertionError("Trigger must require callback authentication")