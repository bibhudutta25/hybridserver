from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..adapters.aws_ec2 import EC2Target
from ..adapters.aws_lambda import LambdaTarget
from ..adapters.virtualbox import VirtualBoxTarget
from ..models import Deployment
from ..schemas import DeploymentCreate


def create_deployment(db: Session, request: DeploymentCreate) -> Deployment:
    settings = get_settings()
    from urllib.parse import urlsplit

    host = (urlsplit(request.repository_url).hostname or "").lower().rstrip(".")
    if host not in settings.trusted_git_hosts:
        raise HTTPException(status_code=422, detail="Repository host is not in the configured Git host allowlist")
    canonical_url = request.repository_url.rstrip("/").removesuffix(".git").lower()
    if canonical_url not in settings.trusted_git_repositories:
        raise HTTPException(status_code=422, detail="Repository URL is not in the configured trusted repository list")

    deployment_id = str(uuid4())
    deployment = Deployment(
        id=deployment_id,
        project_name=request.project_name,
        repository_url=request.repository_url,
        branch=request.branch,
        deployment_mode=request.deployment_mode,
        target=request.target,
        status="queued",
        image_tag=f"bridgeops:{deployment_id.replace('-', '')[:12]}",
    )
    db.add(deployment)
    db.commit()
    db.refresh(deployment)
    return deployment


def list_deployments(db: Session) -> list[Deployment]:
    return list(db.scalars(select(Deployment).order_by(Deployment.created_at.desc())).all())


def get_deployment(db: Session, deployment_id: str) -> Deployment:
    deployment = db.get(Deployment, deployment_id)
    if deployment is None:
        raise HTTPException(status_code=404, detail="Deployment not found")
    return deployment


def validate_deployment_target(target: str) -> None:
    adapters = {
        "aws_ec2": [EC2Target()],
        "virtualbox": [VirtualBoxTarget()],
        "both": [EC2Target(), VirtualBoxTarget()],
        "aws_lambda": [LambdaTarget()],
    }
    statuses = [adapter.health() for adapter in adapters[target]]
    unavailable = [status for status in statuses if status.status != "connected"]
    if unavailable:
        detail = "; ".join(f"{status.name}: {status.detail or status.status}" for status in unavailable)
        raise HTTPException(status_code=503, detail=f"Selected deployment target is not ready: {detail}")