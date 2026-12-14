from botocore.config import Config
from botocore.exceptions import ClientError

import boto3

from ..config import Settings, get_settings


class AwsSecurityGroup:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def _client(self):
        options = {
            "region_name": self.settings.aws_region,
            "config": Config(connect_timeout=3, read_timeout=8, retries={"max_attempts": 2}),
        }
        if self.settings.aws_access_key_id and self.settings.aws_secret_access_key:
            options["aws_access_key_id"] = self.settings.aws_access_key_id
            options["aws_secret_access_key"] = self.settings.aws_secret_access_key
        return boto3.client("ec2", **options)

    @staticmethod
    def _permission(rule: dict[str, object]) -> dict[str, object]:
        permission: dict[str, object] = {
            "IpProtocol": rule["protocol"],
            "FromPort": rule["port"],
            "ToPort": rule["port"],
        }
        cidr = str(rule["source_cidr"])
        item = {"CidrIp": cidr} if ":" not in cidr else {"CidrIpv6": cidr}
        description = str(rule.get("description", ""))[:255]
        if description:
            item["Description"] = description
        permission["Ipv6Ranges" if ":" in cidr else "IpRanges"] = [item]
        return permission

    @staticmethod
    def _already_present(group: dict[str, object], rule: dict[str, object]) -> bool:
        cidr = str(rule["source_cidr"])
        cidr_key = "CidrIpv6" if ":" in cidr else "CidrIp"
        for permission in group.get("IpPermissions", []):
            if permission.get("IpProtocol") != rule["protocol"]:
                continue
            if permission.get("FromPort") != rule["port"] or permission.get("ToPort") != rule["port"]:
                continue
            ranges = permission.get("Ipv6Ranges" if ":" in cidr else "IpRanges", [])
            if any(item.get(cidr_key) == cidr for item in ranges):
                return True
        return False

    def _group(self) -> tuple[object, dict[str, object]]:
        if not self.settings.aws_region or not self.settings.aws_security_group_id:
            raise RuntimeError("AWS region or configured Security Group is missing")
        client = self._client()
        response = client.describe_security_groups(GroupIds=[self.settings.aws_security_group_id])
        groups = response.get("SecurityGroups", [])
        if not groups:
            raise RuntimeError("Configured AWS Security Group was not found")
        return client, groups[0]

    def apply(self, rule: dict[str, object]) -> str:
        client, group = self._group()
        if self._already_present(group, rule):
            return "Equivalent ingress permission already exists"
        client.authorize_security_group_ingress(
            GroupId=self.settings.aws_security_group_id,
            IpPermissions=[self._permission(rule)],
        )
        return "Ingress permission applied to the configured AWS Security Group"

    def revoke(self, rule: dict[str, object]) -> str:
        client, group = self._group()
        if not self._already_present(group, rule):
            return "Equivalent ingress permission was already absent"
        try:
            client.revoke_security_group_ingress(
                GroupId=self.settings.aws_security_group_id,
                IpPermissions=[self._permission(rule)],
            )
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code", "")
            if code not in {"InvalidPermission.NotFound", "InvalidGroup.NotFound"}:
                raise
        return "Exact ingress permission removed from the configured AWS Security Group"