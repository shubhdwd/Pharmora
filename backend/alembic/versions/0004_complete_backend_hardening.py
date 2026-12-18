"""Complete backend hardening: stock_transactions ledger, fulfilled_at, DB constraints & indexes.

Revision ID: 0004_complete_backend_hardening
Revises: 0003_dev2_operational_tables
Create Date: 2026-12-18 16:40:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_complete_backend_hardening"
down_revision: Union[str, Sequence[str], None] = "0003_dev2_operational_tables"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    op.create_table(
        "stock_transactions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("pharmacy_id", sa.String(length=36), nullable=False),
        sa.Column("medicine_id", sa.String(length=36), nullable=False),
        sa.Column("stock_batch_id", sa.String(length=36), nullable=True),
        sa.Column("transaction_type", sa.String(length=32), nullable=False),
        sa.Column("quantity_delta", sa.Integer(), nullable=False),
        sa.Column("balance_after", sa.Integer(), nullable=False),
        sa.Column("reference_id", sa.String(length=100), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["medicine_id"], ["medicine_master.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["pharmacy_id"], ["pharmacies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["stock_batch_id"], ["stock_batches.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_stock_transactions_pharmacy_id", "stock_transactions", ["pharmacy_id"])
    op.create_index("ix_stock_transactions_medicine_id", "stock_transactions", ["medicine_id"])
    op.create_index("ix_stock_transactions_stock_batch_id", "stock_transactions", ["stock_batch_id"])
    op.create_index("ix_stock_transactions_transaction_type", "stock_transactions", ["transaction_type"])
    op.create_index("ix_stock_transactions_created_at", "stock_transactions", ["created_at"])

    op.add_column(
        "reservations",
        sa.Column("fulfilled_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_search_events_area_med_created",
        "search_events",
        ["area_cell", "medicine_id", "created_at"],
    )

    if is_pg:
        op.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_alerts_active_open "
            "ON alerts (pharmacy_id, medicine_id, alert_type, COALESCE(stock_batch_id, '')) "
            "WHERE status IN ('open', 'acknowledged')"
        )
        op.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_notify_subscriptions_active "
            "ON notify_subscriptions (anonymous_user_id, medicine_id, area_code) "
            "WHERE is_active = true"
        )
        op.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS uq_notifications_sub_pharmacy "
            "ON notifications (subscription_id, pharmacy_id)"
        )
        op.execute(
            "ALTER TABLE stock_batches ADD CONSTRAINT ck_stock_batches_qty_nonneg CHECK (quantity >= 0)"
        )
        op.execute(
            "ALTER TABLE reservations ADD CONSTRAINT ck_reservations_qty_pos CHECK (quantity > 0)"
        )
        op.execute(
            "ALTER TABLE surplus_listings ADD CONSTRAINT ck_surplus_listings_qty_nonneg CHECK (available_quantity >= 0)"
        )
        op.execute(
            "ALTER TABLE surplus_requests ADD CONSTRAINT ck_surplus_requests_qty_pos CHECK (requested_quantity > 0)"
        )
        op.execute(
            "ALTER TABLE reorder_suggestions ADD CONSTRAINT ck_reorder_qty_nonneg CHECK (suggested_quantity >= 0)"
        )


def downgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"

    if is_pg:
        op.execute("ALTER TABLE reorder_suggestions DROP CONSTRAINT IF EXISTS ck_reorder_qty_nonneg")
        op.execute("ALTER TABLE surplus_requests DROP CONSTRAINT IF EXISTS ck_surplus_requests_qty_pos")
        op.execute("ALTER TABLE surplus_listings DROP CONSTRAINT IF EXISTS ck_surplus_listings_qty_nonneg")
        op.execute("ALTER TABLE reservations DROP CONSTRAINT IF EXISTS ck_reservations_qty_pos")
        op.execute("ALTER TABLE stock_batches DROP CONSTRAINT IF EXISTS ck_stock_batches_qty_nonneg")
        op.execute("DROP INDEX IF EXISTS uq_notifications_sub_pharmacy")
        op.execute("DROP INDEX IF EXISTS uq_notify_subscriptions_active")
        op.execute("DROP INDEX IF EXISTS uq_alerts_active_open")

    op.drop_index("ix_search_events_area_med_created", table_name="search_events")
    op.drop_column("reservations", "fulfilled_at")
    op.drop_table("stock_transactions")
