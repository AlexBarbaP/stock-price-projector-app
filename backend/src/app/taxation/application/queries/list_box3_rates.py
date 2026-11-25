"""Query: every year that has Box 3 rates."""

from collections.abc import Sequence

from app.taxation.application.ports.outbound.box3_rates import Box3RatesReader
from app.taxation.domain.box3_rates import Box3Rates


class ListBox3Rates:
    def __init__(self, reader: Box3RatesReader) -> None:
        self._reader = reader

    async def __call__(self) -> Sequence[Box3Rates]:
        return await self._reader.list_all()
