import ipaddress
import json
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..adapters.aws_security_group import AwsSecurityGroup
from ..adapters.ufw import UfwTarget
from ..config import get_settings
from ..models import SecurityAudit, SecurityRule


def rule_snapshot(rule: SecurityRule) -> dict[str, object]:
    return {
        "target": rule.target,
        "protocol": rule.protocol,
        "port": rule.port,
        "source_cidr": rule.source_cidr,
        "description": rule.description,
    }


def latest_applied_snapshot(db: Session, rule_id: str) -> dict[str, object] | None:
    audit = db.scalar(
        select(SecurityAudit)
        .where(SecurityAudit.rule_id == rule_id, SecurityAudit.operation.in_(["apply", "revoke"]), SecurityAudit.status == "success")
        .order_by(SecurityAudit.created_at.desc())
    )
    if not audit or audit.operation == "revoke":
        return None
    try:
        return json.loads(audit.message)
    except (TypeError, json.JSONDecodeError):
        return None


def _protect_admin_ssh(rule: dict[str, object]) -> None:
    settings = get_settings()
    if rule["protocol"] != "tcp" or rule["port"] != 22 or not settings.admin_ssh_cidr:
        return
    try:
        administrator = ipaddress.ip_network(settings.admin_ssh_cidr, strict=True)
        source = ipaddress.ip_network(str(rule["source_cidr"]), strict=True)
    except ValueError as exc:
        raise HTTPException(status_code=503, detail="ADMIN_SSH_CIDR must be a valid network before changing SSH rules") from exc
    if administrator.version == source.version and administrator.subnet_of(source):
        raise HTTPException(status_code=409, detail="This rule includes the configured administrator SSH network and cannot be revoked")


def _target(snapshot: dict[str, object]):
    if snapshot["target"] == "aws_ec2":
        return AwsSecurityGroup()
    if snapshot["target"] == "virtualbox":
        return UfwTarget()
    raise HTTPException(status_code=422, detail="Unsupported security rule target")


def _write_audit(db: Session, rule: SecurityRule, operation: str, status: str, message: str) -> None:
    db.add(SecurityAudit(
        id=str(uuid4()),
        rule_id=rule.id,
        target=rule.target,
        operation=operation,
        status=status,
        message=message[:2000],
    ))


def apply_rule(db: Session, rule: SecurityRule, confirm_public_access: bool) -> dict[str, str]:
    network = ipaddress.ip_network(rule.source_cidr)
    if network.prefixlen < network.max_prefixlen and not confirm_public_access:
        raise HTTPException(status_code=400, detail="Explicit confirmation is required for broad public access")

    previous = latest_applied_snapshot(db, rule.id)
    if not rule.enabled:
        if previous:
            _protect_admin_ssh(previous)
            try:
                message = _target(previous).revoke(previous)
            except Exception as exc:
                raise HTTPException(status_code=502, detail=f"Disabled rule could not be removed: {type(exc).__name__}") from exc
            _write_audit(db, rule, "revoke", "success", message)
            rule.last_apply_status = "success"
            rule.last_apply_message = "Disabled rule removed from configured infrastructure"
            rule.last_applied_at = datetime.now(timezone.utc)
            db.commit()
            return {"status": "success", "message": rule.last_apply_message}
        rule.last_apply_status = "success"
        rule.last_apply_message = "Disabled rule is not applied"
        rule.last_applied_at = datetime.now(timezone.utc)
        db.commit()
        return {"status": "success", "message": rule.last_apply_message}

    current = rule_snapshot(rule)
    try:
        if previous != current:
            _target(current).apply(current)
            if previous:
                _protect_admin_ssh(previous)
                _target(previous).revoke(previous)
        now = datetime.now(timezone.utc)
        rule.last_apply_status = "success"
        rule.last_apply_message = "Applied to configured infrastructure"
        rule.last_applied_at = now
        _write_audit(db, rule, "apply", "success", json.dumps(current, separators=(",", ":")))
        db.commit()
        return {"status": "success", "message": rule.last_apply_message}
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        rule.last_apply_status = "failed"
        rule.last_apply_message = f"Apply failed: {type(exc).__name__}"
        rule.last_applied_at = datetime.now(timezone.utc)
        _write_audit(db, rule, "apply", "failed", rule.last_apply_message)
        db.commit()
        raise HTTPException(status_code=502, detail=rule.last_apply_message) from exc


def revoke_rule_before_delete(db: Session, rule: SecurityRule) -> None:
    applied = latest_applied_snapshot(db, rule.id)
    if not applied:
        return
    try:
        _protect_admin_ssh(applied)
        message = _target(applied).revoke(applied)
        _write_audit(db, rule, "revoke", "success", message)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        _write_audit(db, rule, "delete", "failed", f"Delete failed: {type(exc).__name__}")
        db.commit()
        raise HTTPException(status_code=502, detail="Applied infrastructure rule could not be safely removed; saved rule was retained") from exc