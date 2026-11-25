"""Outbound port: one parser per broker export format."""

from typing import Protocol

from app.portfolio.domain.imports import ImportFormat, ParseResult


class BrokerStatementParser(Protocol):
    @property
    def format(self) -> ImportFormat: ...

    def detect(self, content: str) -> bool:
        """Whether the file is in this parser's format; never raises."""
        ...

    def parse(self, content: str) -> ParseResult:
        """Turn the file into rows, ignored rows and row errors, and nothing else."""
        ...

    def market_exchange(self, broker_code: str) -> str | None:
        """The Market Data exchange identifier of a broker exchange code; None when unknown."""
        ...
