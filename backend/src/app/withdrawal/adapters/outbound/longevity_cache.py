"""`LongevityCache` in process: a small LRU (one user, one process; spec 11, Grill Decision 15)."""

from collections import OrderedDict

from app.withdrawal.application.longevity_results import LongevityKey, LongevityProjection

DEFAULT_SIZE = 32


class InProcessLongevityCache:
    def __init__(self, size: int = DEFAULT_SIZE) -> None:
        self._size = size
        self._entries: OrderedDict[LongevityKey, LongevityProjection] = OrderedDict()

    def get(self, key: LongevityKey) -> LongevityProjection | None:
        projection = self._entries.get(key)
        if projection is not None:
            self._entries.move_to_end(key)
        return projection

    def put(self, key: LongevityKey, projection: LongevityProjection) -> None:
        self._entries[key] = projection
        self._entries.move_to_end(key)
        while len(self._entries) > self._size:
            self._entries.popitem(last=False)
