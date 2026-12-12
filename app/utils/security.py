import secrets
from flask import abort, current_app, request, session
from flask_login import current_user
from app.extensions import db
from app.models import ActivityLog


def generate_csrf_token() -> str:
    """Return or generate a per-session CSRF token."""
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)
    return session["_csrf_token"]


def validate_csrf() -> None:
    """Validate CSRF token on mutating HTTP requests when enabled."""
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        token = request.form.get("csrf_token") or request.headers.get("X-CSRFToken")
        session_token = session.get("_csrf_token")
        if not session_token or not token or not secrets.compare_digest(token, session_token):
            abort(403, description="Invalid or missing CSRF token.")


def log_activity(action: str, module: str, target_id=None, details: str = None, user_id=None) -> None:
    """Record an administrative or security-relevant event."""
    uid = user_id
    if uid is None and current_user and current_user.is_authenticated:
        uid = current_user.id
    ip_addr = request.remote_addr if request else None
    entry = ActivityLog(
        user_id=uid,
        action=action,
        module=module,
        target_id=str(target_id) if target_id is not None else None,
        details=details,
        ip_address=ip_addr,
    )
    db.session.add(entry)
