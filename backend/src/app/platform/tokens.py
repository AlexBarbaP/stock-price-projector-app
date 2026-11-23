"""Token generator adapter. The port is `app.ports.tokens.TokenGenerator`."""

import secrets

TOKEN_BYTES = 32  # 256 bits


class SecretsTokenGenerator:
    """Production adapter: `secrets.token_urlsafe` over 32 random bytes."""

    def new_token(self) -> str:
        return secrets.token_urlsafe(TOKEN_BYTES)
