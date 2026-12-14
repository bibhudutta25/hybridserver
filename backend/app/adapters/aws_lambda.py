from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

import boto3

from ..config import Settings, get_settings
from .base import TargetStatus


class LambdaTarget:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def health(self) -> TargetStatus:
        configured = bool(self.settings.aws_region and self.settings.aws_lambda_function_name)
        if not configured:
            return TargetStatus("aws_lambda", "AWS Lambda", "serverless", False, "unconfigured")
        options = {
            "region_name": self.settings.aws_region,
            "config": Config(connect_timeout=3, read_timeout=5, retries={"max_attempts": 2}),
        }
        if self.settings.aws_access_key_id and self.settings.aws_secret_access_key:
            options["aws_access_key_id"] = self.settings.aws_access_key_id
            options["aws_secret_access_key"] = self.settings.aws_secret_access_key
        try:
            response = boto3.client("lambda", **options).get_function_configuration(
                FunctionName=self.settings.aws_lambda_function_name,
            )
            state = response.get("State", "Unknown")
            update = response.get("LastUpdateStatus", "Successful")
            status = "connected" if state == "Active" and update == "Successful" else "unavailable"
            detail = f"Function state: {state}; last update: {update}"
            return TargetStatus("aws_lambda", "AWS Lambda", "serverless", True, status, None, detail)
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "AWS request failed")
            return TargetStatus("aws_lambda", "AWS Lambda", "serverless", True, "unavailable", None, f"AWS check failed: {code}")
        except (BotoCoreError, OSError) as exc:
            return TargetStatus("aws_lambda", "AWS Lambda", "serverless", True, "unavailable", None, f"AWS check failed: {type(exc).__name__}")