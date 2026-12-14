import re
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Deployment
from ..schemas import DeploymentCreate, DeploymentResponse
from ..services.deployment_service import create_deployment, get_deployment, list_deployments, validate_deployment_target
from ..services.jenkins_service import trigger_job

router = APIRouter(prefix="/api/deployments", tags=["deployments"])


def sanitize_error(message: str) -> str:
    message = re.sub(r"(?i)(token|password|secret|authorization)(\s*[:=]\s*)\S+", r"\1\2[redacted]", message)
    message = re.sub(r"https?://[^\s/@:]+:[^\s/@]+@", "https://[redacted]@", message)
    return message.replace("\r", " ").replace("\n", " ")[:2000]


@router.get("", response_model=list[DeploymentResponse])
def deployments_list(db: Session = Depends(get_db)) -> list[Deployment]:
    return list_deployments(db)


@router.post("", response_model=DeploymentResponse, status_code=201)
def deployments_create(request: DeploymentCreate, db: Session = Depends(get_db)) -> Deployment:
    return create_deployment(db, request)


@router.get("/{deployment_id}", response_model=DeploymentResponse)
def deployment_detail(deployment_id: str, db: Session = Depends(get_db)) -> Deployment:
    return get_deployment(db, deployment_id)


@router.post("/{deployment_id}/trigger", response_model=DeploymentResponse)
def deployment_trigger(deployment_id: str, db: Session = Depends(get_db)) -> Deployment:
    deployment = get_deployment(db, deployment_id)
    if deployment.status != "queued" or deployment.jenkins_queue_id:
        raise HTTPException(status_code=409, detail="Deployment has already been triggered or is terminal")

    settings = get_settings()
    parameters = {
        "DEPLOYMENT_ID": deployment.id,
        "REPOSITORY_URL": deployment.repository_url,
        "BRANCH": deployment.branch,
        "DEPLOYMENT_MODE": deployment.deployment_mode,
        "DEPLOYMENT_TARGET": deployment.target,
        "IMAGE_TAG": deployment.image_tag,
    }
    try:
        validate_deployment_target(deployment.target)
        deployment.jenkins_queue_id = trigger_job(settings, parameters)
        deployment.updated_at = datetime.now(timezone.utc)
        db.commit()
    except (ValueError, HTTPException) as exc:
        deployment.status = "failed"
        deployment.error_message = sanitize_error(str(exc))
        deployment.completed_at = datetime.now(timezone.utc)
        db.commit()
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=503, detail=deployment.error_message) from exc
    except Exception as exc:
        deployment.status = "failed"
        deployment.error_message = "Jenkins request failed; check backend logs and Jenkins availability"
        deployment.completed_at = datetime.now(timezone.utc)
        db.commit()
        raise HTTPException(status_code=502, detail=deployment.error_message) from exc
    return deployment

