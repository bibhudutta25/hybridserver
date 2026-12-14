import hmac
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..models import Deployment
from ..schemas import DeploymentEvent, DeploymentResponse
from ..services.deployment_service import get_deployment
from .deployments import sanitize_error

router = APIRouter(prefix="/api/internal/deployments", tags=["internal callbacks"])


@router.post("/{deployment_id}/events", response_model=DeploymentResponse)
def deployment_event(
    deployment_id: str,
    event: DeploymentEvent,
    token: str | None = Header(default=None, alias="X-BridgeOps-Token"),
    db: Session = Depends(get_db),
) -> Deployment:
    expected = get_settings().jenkins_callback_token
    if not expected or not token or not hmac.compare_digest(token, expected):
        raise HTTPException(status_code=401, detail="Invalid callback authentication")

    deployment = get_deployment(db, deployment_id)
    valid_transitions = {
        "queued": {"queued", "running", "success", "failed", "cancelled"},
        "running": {"running", "success", "failed", "cancelled"},
        "success": {"success"},
        "failed": {"failed"},
        "cancelled": {"cancelled"},
    }
    if event.status not in valid_transitions[deployment.status]:
        raise HTTPException(status_code=409, detail="Invalid deployment status transition")
    if event.jenkins_build_url:
        configured_origin = get_settings().jenkins_url.rstrip("/")
        if not configured_origin or not event.jenkins_build_url.startswith(configured_origin + "/"):
            raise HTTPException(status_code=422, detail="Build URL must belong to configured Jenkins")

    deployment.status = event.status
    deployment.target_result = event.target_result
    deployment.error_message = sanitize_error(event.error_message) if event.error_message else None
    deployment.jenkins_build_number = event.jenkins_build_number or deployment.jenkins_build_number
    deployment.jenkins_build_url = event.jenkins_build_url or deployment.jenkins_build_url
    deployment.updated_at = datetime.now(timezone.utc)
    if event.status in {"success", "failed", "cancelled"}:
        deployment.completed_at = deployment.updated_at
    db.commit()
    db.refresh(deployment)
    return deployment