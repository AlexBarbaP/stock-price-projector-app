import pytest
from sqlalchemy import ForeignKey, text
from sqlalchemy.exc import InvalidRequestError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import Mapped, mapped_column

from app.platform.persistence import module_base, relationship


def test_module_base_tables_live_in_the_module_schema():
    base = module_base("demo")

    class Thing(base):
        __tablename__ = "thing"
        id: Mapped[int] = mapped_column(primary_key=True)

    assert Thing.__table__.schema == "demo"
    assert base.metadata.schema == "demo"


def test_each_module_base_has_its_own_metadata():
    assert module_base("a").metadata is not module_base("b").metadata


def test_relationships_default_to_lazy_raise_but_can_be_overridden():
    base = module_base("demo2")

    class Parent(base):
        __tablename__ = "parent"
        id: Mapped[int] = mapped_column(primary_key=True)
        children: Mapped[list[Child]] = relationship("Child")
        eager: Mapped[list[Child]] = relationship("Child", lazy="selectin", viewonly=True)

    class Child(base):
        __tablename__ = "child"
        id: Mapped[int] = mapped_column(primary_key=True)
        parent_id: Mapped[int] = mapped_column(ForeignKey("demo2.parent.id"))

    from sqlalchemy.orm import configure_mappers

    configure_mappers()
    assert Parent.children.property.lazy == "raise"
    assert Parent.eager.property.lazy == "selectin"


async def test_lazy_relationship_access_raises_against_a_real_database(postgres_url: str):
    """00b P2 lazy-loading guard: reading an unloaded relationship raises, it never queries."""
    base = module_base("lazy_proof")

    class Parent(base):
        __tablename__ = "parent"
        id: Mapped[int] = mapped_column(primary_key=True)
        children: Mapped[list[Child]] = relationship("Child")

    class Child(base):
        __tablename__ = "child"
        id: Mapped[int] = mapped_column(primary_key=True)
        parent_id: Mapped[int] = mapped_column(ForeignKey("lazy_proof.parent.id"))

    engine = create_async_engine(postgres_url)
    try:
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA IF EXISTS lazy_proof CASCADE"))
            await conn.execute(text("CREATE SCHEMA lazy_proof"))
            await conn.run_sync(base.metadata.create_all)
        async with AsyncSession(engine) as session:
            session.add_all([Parent(id=1), Child(id=1, parent_id=1)])
            await session.commit()
            session.expunge_all()
            parent = await session.get(Parent, 1)
            assert parent is not None
            with pytest.raises(InvalidRequestError):
                _ = parent.children
        async with engine.begin() as conn:
            await conn.execute(text("DROP SCHEMA lazy_proof CASCADE"))
    finally:
        await engine.dispose()


async def test_the_engine_hides_bound_parameters_in_database_errors(postgres_url: str):
    from sqlalchemy.exc import DBAPIError

    from app.platform.database import create_engine
    from app.platform.settings import Settings

    planted = "planted-parameter-value"
    engine = create_engine(Settings(db_password="test", database_url=postgres_url))
    try:
        async with engine.connect() as conn:
            with pytest.raises(DBAPIError) as raised:
                await conn.execute(
                    text("SELECT 1 FROM no_such_table WHERE name = :name"), {"name": planted}
                )
    finally:
        await engine.dispose()

    assert planted not in str(raised.value)
