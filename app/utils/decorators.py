from functools import wraps
from flask import abort
from flask_login import current_user, login_required


def role_required(*roles):
    """Ensure the authenticated user holds one of the allowed roles."""
    def decorator(func):
        @wraps(func)
        @login_required
        def wrapper(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return func(*args, **kwargs)
        return wrapper
    return decorator
