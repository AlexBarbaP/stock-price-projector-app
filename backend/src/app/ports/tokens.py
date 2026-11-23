"""Session token generator port. Adapters live in `app.platform.tokens`."""

from typing import Protocol


class TokenGenerator(Protocol):
    def new_token(self) -> str:
        """A fresh, unguessable token (256 random bits), safe to put in a cookie."""
        ...
