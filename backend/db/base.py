"""
SQLAlchemy Declarative Base
-----------------------------
Single source of truth for the ORM metadata registry.

All model classes (incident.py, trace.py, …) must import `Base` from
this module and inherit from it so that `Base.metadata.create_all()` and
Alembic's autogenerate can discover every table.

Usage::

    from backend.db.base import Base

    class MyModel(Base):
        __tablename__ = "my_table"
        ...
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Project-wide SQLAlchemy declarative base.

    Extend this class with any shared mixins (e.g., TimestampMixin,
    SoftDeleteMixin) before the models are defined.
    """
    __allow_unmapped__ = True
    # TODO: Add TimestampMixin (created_at, updated_at) as a mixin or here
    # TODO: Add __abstract__ = True if this class should not create a table
    pass
