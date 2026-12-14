import json

from lambda_function import lambda_handler


def test_lambda_handler_returns_json_response() -> None:
    response = lambda_handler({"name": "demo"}, None)

    assert response["statusCode"] == 200
    assert json.loads(response["body"]) == {"message": "Hello from demo", "status": "ok"}