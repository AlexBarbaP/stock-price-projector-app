"""How a session token is stored: only its SHA-256 hash.

A leaked database then holds no live session.
"""

import hashlib


def hash_token(token: str) -> str:
    """Hex SHA-256 of the token. Pure: the same token always gives the same hash."""
    return hashlib.sha256(token.encode()).hexdigest()
