from fastapi import APIRouter

from ..adapters.aws_ec2 import EC2Target
from ..adapters.aws_lambda import LambdaTarget
from ..adapters.virtualbox import VirtualBoxTarget

router = APIRouter(prefix="/api", tags=["targets"])


@router.get("/targets")
def targets_list() -> list[dict[str, object]]:
    return [adapter.health().as_dict() for adapter in (EC2Target(), VirtualBoxTarget(), LambdaTarget())]