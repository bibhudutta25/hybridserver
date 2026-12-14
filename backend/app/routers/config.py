from fastapi import APIRouter

from ..config import get_settings

router = APIRouter(prefix="/api", tags=["configuration"])


@router.get("/config")
def configuration() -> dict[str, object]:
    settings = get_settings()
    return {
        "app_env": settings.app_env,
        "jenkins_configured": bool(settings.jenkins_url and settings.jenkins_user and settings.jenkins_api_token and settings.jenkins_callback_token),
        "aws_ec2_configured": bool(settings.aws_region and settings.aws_ec2_instance_id and settings.aws_ec2_host),
        "aws_security_group_configured": bool(settings.aws_region and settings.aws_security_group_id),
        "aws_lambda_configured": bool(settings.aws_region and settings.aws_lambda_function_name),
        "virtualbox_configured": bool(settings.virtualbox_vm_name and settings.private_vm_host),
    }