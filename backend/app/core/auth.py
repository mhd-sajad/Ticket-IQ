"""
Admin protection for actions that change the live model.
"""
import hmac
import os
from typing import Optional

from fastapi import Header, HTTPException


def require_admin(x_admin_token: Optional[str] = Header(default=None)) -> None:
    """Allow the request only if X-Admin-Token matches the ADMIN_TOKEN variable."""
    expected = os.getenv("ADMIN_TOKEN", "").strip()
    if not expected:
        raise HTTPException(status_code=503, detail="Retraining is turned off on this server.")
    if not hmac.compare_digest((x_admin_token or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Retraining needs a valid admin token.")
