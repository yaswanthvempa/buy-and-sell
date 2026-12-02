from functools import wraps

from flask import abort
from flask_login import current_user, login_required


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def approved_vendor_required(view):
    @wraps(view)
    @role_required("vendor")
    def wrapped(*args, **kwargs):
        if not current_user.vendor or current_user.vendor.status != "approved":
            abort(403, description="Your vendor account must be approved first.")
        return view(*args, **kwargs)

    return wrapped
