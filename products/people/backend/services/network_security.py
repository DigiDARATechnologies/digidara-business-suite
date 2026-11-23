import ipaddress
import logging
import socket
from urllib.parse import urlparse
from typing import Tuple

logger = logging.getLogger(__name__)

BLOCKED_NETWORKS = [
    ipaddress.ip_network("127.0.0.0/8"),          # Loopback
    ipaddress.ip_network("10.0.0.0/8"),           # Private Class A
    ipaddress.ip_network("172.16.0.0/12"),        # Private Class B
    ipaddress.ip_network("192.168.0.0/16"),       # Private Class C
    ipaddress.ip_network("169.254.0.0/16"),       # Link-local / Cloud Metadata (169.254.169.254)
    ipaddress.ip_network("0.0.0.0/8"),            # Current network
    ipaddress.ip_network("224.0.0.0/4"),          # Multicast
    ipaddress.ip_network("240.0.0.0/4"),          # Reserved
]

BLOCKED_IPV6_NETWORKS = [
    ipaddress.ip_network("::1/128"),              # Loopback
    ipaddress.ip_network("fc00::/7"),             # Unique local address
    ipaddress.ip_network("fe80::/10"),            # Link-local address
]


def is_ip_blocked(ip_str: str) -> bool:
    """Checks whether an IP address belongs to internal, loopback, or cloud-metadata ranges."""
    try:
        ip = ipaddress.ip_address(ip_str)
        if ip.version == 4:
            for net in BLOCKED_NETWORKS:
                if ip in net:
                    return True
        elif ip.version == 6:
            for net in BLOCKED_IPV6_NETWORKS:
                if ip in net:
                    return True
        return False
    except ValueError:
        return True


def validate_outbound_url(url: str, allow_private: bool = False) -> Tuple[bool, str]:
    """Validates an outbound URL to prevent Server-Side Request Forgery (SSRF).

    Ensures:
    1. Scheme is strictly HTTP or HTTPS.
    2. Host is not empty and resolves to a valid public IP.
    3. Host does not resolve to loopback, RFC1918 private subnets, or cloud metadata endpoints.

    Returns:
        (is_valid: bool, reason: str)
    """
    if not url or not isinstance(url, str):
        return False, "URL must be a non-empty string"

    url = url.strip()
    try:
        parsed = urlparse(url)
    except Exception as e:
        return False, f"Malformed URL: {e}"

    if parsed.scheme.lower() not in ("http", "https"):
        return False, f"Forbidden URL scheme '{parsed.scheme}'. Only http and https are permitted."

    hostname = parsed.hostname
    if not hostname:
        return False, "URL missing valid hostname"

    # Fast-check common metadata & loopback hosts
    lower_host = hostname.lower()
    if lower_host in ("localhost", "127.0.0.1", "::1", "metadata.google.internal", "instance-data"):
        if not allow_private:
            return False, f"Access to localhost/metadata hostname '{hostname}' is blocked."

    if allow_private:
        return True, "Allowed"

    # Resolve hostname to all associated IPs and verify none are private or metadata
    port = parsed.port or (443 if parsed.scheme.lower() == "https" else 80)
    try:
        addr_info = socket.getaddrinfo(hostname, port, proto=socket.IPPROTO_TCP)
        for _, _, _, _, sockaddr in addr_info:
            ip = sockaddr[0]
            if is_ip_blocked(ip):
                logger.warning("SSRF blocked: Host '%s' resolved to forbidden private IP '%s'", hostname, ip)
                return False, f"Destination resolved to restricted IP space ({ip})"
    except socket.gaierror as e:
        return False, f"Failed to resolve hostname '{hostname}': {e}"
    except Exception as e:
        return False, f"DNS resolution error: {e}"

    return True, "Valid"
