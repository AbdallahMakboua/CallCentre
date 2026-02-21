"""Tenant isolation mixin for all tenant-scoped models."""
import uuid

from sqlalchemy import ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


class TenantMixin:
    """
    Mixin that adds tenant_id FK to any model.

    All tenant-scoped tables must inherit this mixin.
    The application layer sets `app.current_tenant_id` on each
    connection so PostgreSQL RLS policies can enforce isolation.
    """

    @declared_attr
    def tenant_id(cls) -> Mapped[uuid.UUID]:  # noqa: N805
        return mapped_column(
            UUID(as_uuid=True),
            ForeignKey("tenants.id", ondelete="CASCADE"),
            nullable=False,
            index=True,
        )

    @declared_attr
    def __table_args__(cls):  # noqa: N805
        # Composite index: tenant_id leading for all filtered queries
        existing = getattr(super(), "__table_args__", ())
        if isinstance(existing, dict):
            existing = ()
        return (
            *existing,
            Index(f"ix_{cls.__tablename__}_tenant_id", "tenant_id"),
        )
