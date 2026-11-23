from datetime import UTC, date, datetime, timedelta
from uuid import UUID

import pytest

from app.platform.clock import FixedClock, SystemClock
from app.platform.ids import SequentialIdGenerator, Uuid7Generator
from app.platform.tokens import SecretsTokenGenerator
from app.ports.ids import IdGenerator
from app.ports.tokens import TokenGenerator


def test_uuid7_generator_yields_version_7_unique_time_ordered_ids():
    gen = Uuid7Generator()
    ids = [gen.new_id() for _ in range(200)]
    assert all(i.version == 7 for i in ids)
    assert len(set(ids)) == 200
    assert ids == sorted(ids)


def test_sequential_fake_is_deterministic_and_valid_uuid():
    gen = SequentialIdGenerator()
    assert gen.new_id() == UUID(int=1)
    assert gen.new_id() == UUID(int=2)
    assert SequentialIdGenerator().new_id() == UUID(int=1)


def test_system_clock_is_tz_aware_utc():
    now = SystemClock().now()
    assert now.utcoffset() == timedelta(0)
    assert abs(now - datetime.now(UTC)) < timedelta(seconds=5)
    assert isinstance(SystemClock().today(), date)


def test_fixed_clock_returns_fixed_instant_and_can_advance():
    clock = FixedClock(datetime(2024, 3, 31, 23, 30, tzinfo=UTC))
    assert clock.today() == date(2024, 3, 31)
    clock.advance(timedelta(hours=1))
    assert clock.now() == datetime(2024, 4, 1, 0, 30, tzinfo=UTC)
    assert clock.today() == date(2024, 4, 1)


def test_fixed_clock_rejects_naive_datetime():
    with pytest.raises(ValueError):
        FixedClock(datetime(2024, 1, 1))


def test_adapters_satisfy_the_id_generator_port():
    gens: list[IdGenerator] = [Uuid7Generator(), SequentialIdGenerator()]
    assert all(isinstance(g.new_id(), UUID) for g in gens)


def test_secrets_token_generator_yields_unique_256_bit_url_safe_tokens():
    gen: TokenGenerator = SecretsTokenGenerator()
    tokens = [gen.new_token() for _ in range(200)]
    assert len(set(tokens)) == 200
    assert all(len(t) == 43 for t in tokens)  # 32 bytes in unpadded URL-safe base64
    assert all(t.replace("-", "").replace("_", "").isalnum() for t in tokens)
