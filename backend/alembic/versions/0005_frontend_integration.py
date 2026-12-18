"""Frontend integration schema extensions (medicine metadata, pharmacy settings, multi-item reservations, surplus price mode).

Revision ID: 0005_frontend_integration
Revises: 0004_complete_backend_hardening
Create Date: 2026-12-18 19:45:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_frontend_integration"
down_revision: Union[str, Sequence[str], None] = "0004_complete_backend_hardening"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("pharmacies", sa.Column("area", sa.String(length=120), nullable=True))
    op.add_column("pharmacies", sa.Column("settings_json", sa.JSON(), nullable=True))
    op.create_index("ix_pharmacies_area", "pharmacies", ["area"])

    op.add_column("medicine_master", sa.Column("category", sa.String(length=64), nullable=True))
    op.add_column("medicine_master", sa.Column("manufacturer", sa.String(length=255), nullable=True))
    op.add_column("medicine_master", sa.Column("unit_cost", sa.Float(), nullable=True))
    op.add_column("medicine_master", sa.Column("barcode", sa.String(length=64), nullable=True))
    op.create_index("ix_medicine_master_category", "medicine_master", ["category"])
    op.create_index("ix_medicine_master_barcode", "medicine_master", ["barcode"])

    op.add_column("reservations", sa.Column("patient_code", sa.String(length=64), nullable=True))
    op.add_column(
        "reservations",
        sa.Column("pickup_window_mins", sa.Integer(), nullable=False, server_default="60"),
    )
    op.add_column("reservations", sa.Column("items_json", sa.JSON(), nullable=True))
    op.add_column("reservations", sa.Column("ready_at", sa.DateTime(timezone=True), nullable=True))

    op.add_column(
        "surplus_listings",
        sa.Column("price_mode", sa.String(length=32), nullable=False, server_default="at_cost"),
    )


def downgrade() -> None:
    op.drop_column("surplus_listings", "price_mode")

    op.drop_column("reservations", "ready_at")
    op.drop_column("reservations", "items_json")
    op.drop_column("reservations", "pickup_window_mins")
    op.drop_column("reservations", "patient_code")

    op.drop_index("ix_medicine_master_barcode", table_name="medicine_master")
    op.drop_index("ix_medicine_master_category", table_name="medicine_master")
    op.drop_column("medicine_master", "barcode")
    op.drop_column("medicine_master", "unit_cost")
    op.drop_column("medicine_master", "manufacturer")
    op.drop_column("medicine_master", "category")

    op.drop_index("ix_pharmacies_area", table_name="pharmacies")
    op.drop_column("pharmacies", "settings_json")
    op.drop_column("pharmacies", "area")
