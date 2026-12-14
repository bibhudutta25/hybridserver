from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import SecurityRule
from ..schemas import ApplyRuleRequest, SecurityRuleCreate, SecurityRuleResponse, SecurityRuleUpdate
from ..services.security_service import apply_rule, revoke_rule_before_delete

router = APIRouter(prefix="/api/security/rules", tags=["security"])


@router.get("", response_model=list[SecurityRuleResponse])
def rules_list(db: Session = Depends(get_db)) -> list[SecurityRule]:
    return list(db.scalars(select(SecurityRule).order_by(SecurityRule.created_at.desc())).all())


@router.post("", response_model=SecurityRuleResponse, status_code=201)
def rule_create(request: SecurityRuleCreate, db: Session = Depends(get_db)) -> SecurityRule:
    rule = SecurityRule(id=str(uuid4()), **request.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule


@router.put("/{rule_id}", response_model=SecurityRuleResponse)
def rule_update(rule_id: str, request: SecurityRuleUpdate, db: Session = Depends(get_db)) -> SecurityRule:
    rule = db.get(SecurityRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Security rule not found")
    for field, value in request.model_dump().items():
        setattr(rule, field, value)
    rule.last_apply_status = "pending"
    rule.last_apply_message = "Saved changes; apply to reconcile infrastructure"
    db.commit()
    db.refresh(rule)
    return rule


@router.delete("/{rule_id}", status_code=204)
def rule_delete(rule_id: str, db: Session = Depends(get_db)) -> None:
    rule = db.get(SecurityRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Security rule not found")
    revoke_rule_before_delete(db, rule)
    db.delete(rule)
    db.commit()


@router.post("/{rule_id}/apply")
def rule_apply(rule_id: str, request: ApplyRuleRequest, db: Session = Depends(get_db)) -> dict[str, str]:
    rule = db.get(SecurityRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Security rule not found")
    return apply_rule(db, rule, request.confirm_public_access)