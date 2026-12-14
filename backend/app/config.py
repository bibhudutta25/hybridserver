from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_env: str = "development"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    database_url: str = "sqlite:///./bridgeops.db"
    frontend_origin: str = "http://localhost:5173"
    git_host_allowlist: str = "github.com,gitlab.com"
    git_repository_allowlist: str = ""

    jenkins_url: str = ""
    jenkins_job: str = "bridgeops-deploy"
    jenkins_user: str = ""
    jenkins_api_token: str = ""
    jenkins_callback_token: str = ""
    backend_callback_url: str = "http://127.0.0.1:8000"

    aws_region: str = ""
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""
    aws_ec2_instance_id: str = ""
    aws_ec2_host: str = ""
    aws_ec2_ssh_user: str = "ubuntu"
    aws_security_group_id: str = ""
    aws_lambda_function_name: str = ""

    vboxmanage_path: str = ""
    virtualbox_vm_name: str = ""
    private_vm_host: str = ""
    private_vm_ssh_user: str = "bridgeops"
    private_vm_key_path: str = ""
    admin_ssh_cidr: str = ""

    aws_ec2_ssh_credential_id: str = "aws-ec2-ssh-key"
    private_vm_ssh_credential_id: str = "private-vm-ssh-key"

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    @property
    def trusted_git_hosts(self) -> set[str]:
        return {host.strip().lower() for host in self.git_host_allowlist.split(",") if host.strip()}

    @property
    def trusted_git_repositories(self) -> set[str]:
        return {url.strip().rstrip("/").removesuffix(".git").lower() for url in self.git_repository_allowlist.split(",") if url.strip()}


@lru_cache
def get_settings() -> Settings:
    return Settings()