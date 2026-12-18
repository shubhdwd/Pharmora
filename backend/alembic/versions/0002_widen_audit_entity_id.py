"""widen audit_logs.entity_id

Revision ID: 0002_widen_audit_entity_id
Revises: 0001_initial
Create Date: 2026-03-13
"""
from alembic import op
import sqlalchemy as sa

revision = '0002_widen_audit_entity_id'
down_revision = '0001_initial'
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute("ALTER TABLE audit_logs ALTER COLUMN entity_id TYPE VARCHAR(255)")
    else:
        with op.batch_alter_table('audit_logs') as batch_op:
            batch_op.alter_column('entity_id', existing_type=sa.String(length=64), type_=sa.String(length=255), existing_nullable=True)


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == 'postgresql':
        op.execute("ALTER TABLE audit_logs ALTER COLUMN entity_id TYPE VARCHAR(64)")
    else:
        with op.batch_alter_table('audit_logs') as batch_op:
            batch_op.alter_column('entity_id', existing_type=sa.String(length=255), type_=sa.String(length=64), existing_nullable=True)
