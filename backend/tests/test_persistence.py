from sqlalchemy import ForeignKey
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
