"""
Per-client rate limiting.
"""
import ipaddress
import os

from fastapi import Request
from slowapi import Limiter

from app.core.config import RATE_LIMIT_DEFAULT

# On Render, every request arrives through its Cloudflare edge, which sets this header
# itself. X-Forwarded-For is not used: Render appends to whatever the client sent, so
# its first entry can be faked.
EDGE_CLIENT_IP_HEADER = "CF-Connecting-IP"


def client_ip(request: Request) -> str:
    """Return the key that identifies a client for rate limiting."""
    address = request.client.host if request.client else "unknown"
    # Render sets RENDER=true. Anywhere else nothing guarantees that the header came
    # from a proxy, so a client could fake it: ignore it and use the connection address.
    if os.getenv("RENDER") == "true":
        address = request.headers.get(EDGE_CLIENT_IP_HEADER, address)
    try:
        ip = ipaddress.ip_address(address.strip())
    except ValueError:
        return request.client.host if request.client else "unknown"
    # One IPv6 user normally controls a whole /64, so count the /64 as one client.
    if ip.version == 6:
        return str(ipaddress.ip_network((ip, 64), strict=False))
    return str(ip)


limiter = Limiter(key_func=client_ip, default_limits=[RATE_LIMIT_DEFAULT])
