from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

import boto3

from ..config import Settings, get_settings
from .base import TargetStatus


class EC2Target:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _client(self):
        options = {
            "region_name": self.settings.aws_region,
            "config": Config(connect_timeout=3, read_timeout=5, retries={"max_attempts": 2}),
        }
        if self.settings.aws_access_key_id and self.settings.aws_secret_access_key:
            options["aws_access_key_id"] = self.settings.aws_access_key_id
            options["aws_secret_access_key"] = self.settings.aws_secret_access_key
        return boto3.client("ec2", **options)

    def health(self) -> TargetStatus:
        configured = bool(
            self.settings.aws_region
            and self.settings.aws_ec2_instance_id
            and self.settings.aws_ec2_host
            and self.settings.aws_ec2_ssh_user
        )
        if not configured:
            return TargetStatus(
                "aws_ec2",
                "AWS EC2",
                "public cloud",
                False,
                "unconfigured",
                detail="AWS region, instance ID, SSH host and user are required",
            )
        try:
            response = self._client().describe_instances(InstanceIds=[self.settings.aws_ec2_instance_id])
            instances = [instance for reservation in response.get("Reservations", []) for instance in reservation.get("Instances", [])]
            if not instances:
                return TargetStatus("aws_ec2", "AWS EC2", "public cloud", True, "unavailable", self.settings.aws_ec2_host or None, "Configured instance was not returned by AWS")
            instance = instances[0]
            state = instance.get("State", {}).get("Name", "unknown")
            groups = {group.get("GroupId") for group in instance.get("SecurityGroups", [])}
            if self.settings.aws_security_group_id:
                self._client().describe_security_groups(GroupIds=[self.settings.aws_security_group_id])
                if self.settings.aws_security_group_id not in groups:
                    return TargetStatus("aws_ec2", "AWS EC2", "public cloud", True, "unavailable", self.settings.aws_ec2_host or None, "Configured Security Group is not attached to the instance")
            address = self.settings.aws_ec2_host or instance.get("PublicDnsName") or instance.get("PublicIpAddress")
            status = "connected" if state == "running" else "unavailable"
            return TargetStatus("aws_ec2", "AWS EC2", "public cloud", True, status, address, f"Instance state: {state}")
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "AWS request failed")
            return TargetStatus("aws_ec2", "AWS EC2", "public cloud", True, "unavailable", self.settings.aws_ec2_host or None, f"AWS check failed: {code}")
        except (BotoCoreError, OSError) as exc:
            return TargetStatus("aws_ec2", "AWS EC2", "public cloud", True, "unavailable", self.settings.aws_ec2_host or None, f"AWS check failed: {type(exc).__name__}")