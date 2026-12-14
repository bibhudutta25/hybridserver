import json


def lambda_handler(event, context):
    name = event.get("name", "BridgeOps") if isinstance(event, dict) else "BridgeOps"
    return {
        "statusCode": 200,
        "body": json.dumps({"message": f"Hello from {name}", "status": "ok"}),
    }