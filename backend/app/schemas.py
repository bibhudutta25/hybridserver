import ipaddress
import re
from typing import Any, Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


DeploymentMode = Literal["public", "private", "hybrid", "lambda"]
DeploymentTarget = Literal["aws_ec2", "virtualbox", "both", "aws_lambda"]
DeploymentStatus = Literal["queued", "running", "success", "failed", "cancelled"]
RuleTarget = Literal["aws_ec2", "virtualbox"]


class DeploymentCreate(BaseModel):
    project_name: str = Field(min_length=1, max_length=80)
    repository_url: str = Field(min_length=8, max_length=2048)
    branch: str = Field(min_length=1, max_length=128)
    deployment_mode: DeploymentMode
    target: DeploymentTarget

    @field_validator("project_name")
    @classmethod
    def clean_project_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Project name cannot be blank")
        return value

    @field_validator("repository_url")
    @classmethod
    def validate_repository_url(cls, value: str) -> str:
        parsed = urlsplit(value.strip())
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Repository must be a public HTTPS URL without embedded credentials")
        host = parsed.hostname.lower().rstrip(".")
        if host in {"localhost", "metadata.google.internal"} or host.endswith(".local"):
            raise ValueError("Repository host is not allowed")
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address and (not address.is_global or address.is_reserved):
            raise ValueError("Repository IP address must be publicly routable")
        if parsed.port not in (None, 443) or not parsed.path.strip("/"):
            raise ValueError("Repository URL must use HTTPS and include a repository path")
        return value.strip()

    @field_validator("branch")
    @classmethod
    def validate_branch(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,127}", value) or ".." in value:
            raise ValueError("Branch contains unsupported characters")
        return value

    @model_validator(mode="after")
    def mode_matches_target(self) -> "DeploymentCreate":
        expected = {
            "public": "aws_ec2",
            "private": "virtualbox",
            "hybrid": "both",
            "lambda": "aws_lambda",
        }[self.deployment_mode]
        if self.target != expected:
            raise ValueError(f"{self.deployment_mode} deployments require target {expected}")
        return self


class DeploymentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    project_name: str
    repository_url: str
    branch: str
    deployment_mode: DeploymentMode
    target: DeploymentTarget
    status: DeploymentStatus
    jenkins_queue_id: str | None
    jenkins_build_number: int | None
    jenkins_build_url: str | None
    image_tag: str
    target_result: dict[str, Any] | None
    error_message: str | None
    created_at: Any
    updated_at: Any
    completed_at: Any


class DeploymentEvent(BaseModel):
    status: DeploymentStatus
    target_result: dict[str, Any] | None = None
    error_message: str | None = Field(default=None, max_length=4000)
    jenkins_build_number: int | None = Field(default=None, ge=1)
    jenkins_build_url: str | None = Field(default=None, max_length=2048)


class SecurityRuleInput(BaseModel):
    target: RuleTarget
    name: str = Field(min_length=1, max_length=80)
    protocol: Literal["tcp", "udp"]
    port: int = Field(ge=1, le=65535)
    source_cidr: str = Field(min_length=1, max_length=64)
    description: str = Field(default="", max_length=240)
    enabled: bool = True

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Rule name cannot be blank")
        return value

    @field_validator("source_cidr")
    @classmethod
    def validate_source_cidr(cls, value: str) -> str:
        try:
            return str(ipaddress.ip_network(value.strip(), strict=True))
        except ValueError as exc:
            raise ValueError("Source must be a valid CIDR network") from exc

    @model_validator(mode="after")
    def block_open_ssh(self) -> "SecurityRuleInput":
        network = ipaddress.ip_network(self.source_cidr)
        minimum_prefix = 24 if network.version == 4 else 64
        if self.protocol == "tcp" and self.port == 22 and network.prefixlen < minimum_prefix:
            raise ValueError("SSH access must be limited to an IPv4 /24 or narrower, or IPv6 /64 or narrower")
        return self


class SecurityRuleCreate(SecurityRuleInput):
    pass


class SecurityRuleUpdate(SecurityRuleInput):
    pass


class SecurityRuleResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    target: RuleTarget
    name: str
    protocol: Literal["tcp", "udp"]
    port: int
    source_cidr: str
    description: str
    enabled: bool
    last_apply_status: str | None
    last_apply_message: str | None
    last_applied_at: Any
    created_at: Any
    updated_at: Any


class ApplyRuleRequest(BaseModel):
    confirm_public_access: bool = False