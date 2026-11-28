"""Outbound port: the transaction scope of reading what a suggestion needs.

The provider is never called inside a scope (ADR 0027): the suggestions read the Import and its
missing Products in one scope, ask the provider after it has closed.
"""

from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from typing import Protocol

from app.portfolio.application.ports.outbound.imports import ImportRepository
from app.portfolio.application.product_matcher import ProductMatcher


@dataclass(frozen=True, slots=True)
class SuggestScope:
    """The collaborators of one read transaction. Leaving the scope ends it."""

    imports: ImportRepository
    matcher: ProductMatcher


class SuggestUnits(Protocol):
    def begin(self) -> AbstractAsyncContextManager[SuggestScope]: ...
