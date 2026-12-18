
"""initial schema

Revision ID: 0001_initial
Revises: 
Create Date: 2026-12-18
"""
from alembic import op
import sqlalchemy as sa

revision = '0001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == 'postgresql'
    if is_pg:
        op.execute('CREATE EXTENSION IF NOT EXISTS postgis')
        op.execute('CREATE EXTENSION IF NOT EXISTS pg_trgm')

    op.create_table('users',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('email', sa.String(length=255), nullable=False),
        sa.Column('password_hash', sa.String(length=255), nullable=False),
        sa.Column('full_name', sa.String(length=255), nullable=False),
        sa.Column('role', sa.String(length=30), nullable=False),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)
    op.create_index('ix_users_role', 'users', ['role'])

    op.create_table('pharmacies',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('license_no', sa.String(length=100)),
        sa.Column('phone', sa.String(length=30)),
        sa.Column('address', sa.Text()),
        sa.Column('city', sa.String(length=100)),
        sa.Column('pincode', sa.String(length=20)),
        sa.Column('lat', sa.Float()),
        sa.Column('lng', sa.Float()),
        sa.Column('geom_wkt', sa.String(length=100)),
        sa.Column('opening_hours', sa.JSON()),
        sa.Column('billing_software', sa.String(length=100)),
        sa.Column('sync_mode', sa.String(length=20), nullable=False, server_default='CONNECTOR'),
        sa.Column('consent_given', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('last_sync_at', sa.DateTime(timezone=True)),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    )
    op.create_index('ix_pharmacies_name', 'pharmacies', ['name'])
    op.create_index('ix_pharmacies_city', 'pharmacies', ['city'])
    op.create_index('ix_pharmacies_license_no', 'pharmacies', ['license_no'], unique=True)
    if is_pg:
        op.execute("ALTER TABLE pharmacies ADD COLUMN geom geography(Point,4326)")
        op.execute("CREATE INDEX ix_pharmacies_geom ON pharmacies USING GIST (geom)")

    op.create_table('pharmacy_users',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.String(length=36), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', sa.String(length=30), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.UniqueConstraint('pharmacy_id', 'user_id', name='uq_pharmacy_user')
    )
    op.create_index('ix_pharmacy_users_pharmacy_id', 'pharmacy_users', ['pharmacy_id'])
    op.create_index('ix_pharmacy_users_user_id', 'pharmacy_users', ['user_id'])

    op.create_table('pharmacy_api_keys',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('key_hash', sa.String(length=64), nullable=False),
        sa.Column('label', sa.String(length=100)),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('last_used_at', sa.DateTime(timezone=True)),
    )
    op.create_index('ix_pharmacy_api_keys_pharmacy_id', 'pharmacy_api_keys', ['pharmacy_id'])
    op.create_index('ix_pharmacy_api_keys_key_hash', 'pharmacy_api_keys', ['key_hash'], unique=True)

    op.create_table('medicine_master',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('brand_name', sa.String(length=255), nullable=False),
        sa.Column('generic_name', sa.String(length=255)),
        sa.Column('salt_composition', sa.String(length=255), nullable=False),
        sa.Column('salt_composition_canonical', sa.String(length=255), nullable=False),
        sa.Column('strength', sa.String(length=100), nullable=False),
        sa.Column('dosage_form', sa.String(length=100), nullable=False),
        sa.Column('pack_size', sa.String(length=100)),
        sa.Column('criticality', sa.String(length=20), nullable=False, server_default='NORMAL'),
        sa.Column('restricted_substitution', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.UniqueConstraint('salt_composition_canonical', 'strength', 'dosage_form', 'brand_name', name='uq_medicine_identity')
    )
    op.create_index('ix_medicine_master_brand_name', 'medicine_master', ['brand_name'])
    op.create_index('ix_medicine_master_generic_name', 'medicine_master', ['generic_name'])
    op.create_index('ix_medicine_master_salt_composition', 'medicine_master', ['salt_composition'])
    op.create_index('ix_medicine_master_salt_canonical', 'medicine_master', ['salt_composition_canonical'])
    op.create_index('ix_medicine_master_strength', 'medicine_master', ['strength'])
    op.create_index('ix_medicine_master_dosage_form', 'medicine_master', ['dosage_form'])
    op.create_index('ix_medicine_master_restricted', 'medicine_master', ['restricted_substitution'])
    if is_pg:
        op.execute("CREATE INDEX ix_medicine_master_brand_trgm ON medicine_master USING GIN (brand_name gin_trgm_ops)")

    op.create_table('medicine_aliases',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('alias_text', sa.String(length=255), nullable=False),
        sa.Column('alias_normalized', sa.String(length=255), nullable=False),
        sa.Column('medicine_id', sa.String(length=36), sa.ForeignKey('medicine_master.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source', sa.String(length=50), nullable=False, server_default='SEED'),
        sa.Column('confirmed', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.UniqueConstraint('alias_normalized', 'medicine_id', name='uq_alias_med')
    )
    op.create_index('ix_medicine_aliases_alias_text', 'medicine_aliases', ['alias_text'])
    op.create_index('ix_medicine_aliases_alias_normalized', 'medicine_aliases', ['alias_normalized'])
    op.create_index('ix_medicine_aliases_medicine_id', 'medicine_aliases', ['medicine_id'])
    if is_pg:
        op.execute("CREATE INDEX ix_medicine_aliases_norm_trgm ON medicine_aliases USING GIN (alias_normalized gin_trgm_ops)")

    op.create_table('stock_batches',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('medicine_id', sa.String(length=36), sa.ForeignKey('medicine_master.id', ondelete='RESTRICT'), nullable=False),
        sa.Column('batch_no', sa.String(length=100), nullable=False),
        sa.Column('quantity', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('expiry_date', sa.Date()),
        sa.Column('as_of', sa.DateTime(timezone=True), nullable=False),
        sa.Column('is_quarantined', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.UniqueConstraint('pharmacy_id', 'medicine_id', 'batch_no', name='uq_stock_batch')
    )
    op.create_index('ix_stock_batches_pharmacy_id', 'stock_batches', ['pharmacy_id'])
    op.create_index('ix_stock_batches_medicine_id', 'stock_batches', ['medicine_id'])
    op.create_index('ix_stock_batches_as_of', 'stock_batches', ['as_of'])

    op.create_table('sales_daily',
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='CASCADE'), primary_key=True),
        sa.Column('medicine_id', sa.String(length=36), sa.ForeignKey('medicine_master.id', ondelete='RESTRICT'), primary_key=True),
        sa.Column('sale_date', sa.Date(), primary_key=True),
        sa.Column('units_sold', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('open_flag', sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column('stockout_flag', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    )

    op.create_table('search_events',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('anon_id', sa.String(length=64), nullable=False),
        sa.Column('medicine_id', sa.String(length=36), sa.ForeignKey('medicine_master.id', ondelete='SET NULL')),
        sa.Column('medicine_query', sa.String(length=255)),
        sa.Column('area_cell', sa.String(length=32), nullable=False),
        sa.Column('radius_km', sa.Float(), nullable=False),
        sa.Column('source', sa.String(length=30), nullable=False, server_default='PATIENT_APP'),
        sa.Column('found', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    )
    op.create_index('ix_search_events_anon_id', 'search_events', ['anon_id'])
    op.create_index('ix_search_events_medicine_id', 'search_events', ['medicine_id'])
    op.create_index('ix_search_events_area_cell', 'search_events', ['area_cell'])
    op.create_index('ix_search_events_created_at', 'search_events', ['created_at'])

    op.create_table('feedback',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('anon_id', sa.String(length=64), nullable=False),
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('medicine_id', sa.String(length=36), sa.ForeignKey('medicine_master.id', ondelete='CASCADE'), nullable=False),
        sa.Column('available', sa.Boolean(), nullable=False),
        sa.Column('reported_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('source', sa.String(length=30), nullable=False, server_default='PATIENT_APP'),
    )
    op.create_index('ix_feedback_anon_id', 'feedback', ['anon_id'])
    op.create_index('ix_feedback_pharmacy_id', 'feedback', ['pharmacy_id'])
    op.create_index('ix_feedback_medicine_id', 'feedback', ['medicine_id'])
    op.create_index('ix_feedback_reported_at', 'feedback', ['reported_at'])

    op.create_table('ingest_logs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_hash', sa.String(length=128), nullable=False),
        sa.Column('source_file', sa.String(length=255)),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('total_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('accepted_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('rejected_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('unmatched_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('review_rows', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('errors', sa.JSON()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.UniqueConstraint('pharmacy_id', 'file_hash', name='uq_ingest_pharmacy_hash')
    )
    op.create_index('ix_ingest_logs_pharmacy_id', 'ingest_logs', ['pharmacy_id'])
    op.create_index('ix_ingest_logs_file_hash', 'ingest_logs', ['file_hash'])
    op.create_index('ix_ingest_logs_status', 'ingest_logs', ['status'])

    op.create_table('audit_logs',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='SET NULL')),
        sa.Column('actor_type', sa.String(length=30), nullable=False),
        sa.Column('actor_id', sa.String(length=64)),
        sa.Column('action', sa.String(length=100), nullable=False),
        sa.Column('entity_type', sa.String(length=50), nullable=False),
        sa.Column('entity_id', sa.String(length=64)),
        sa.Column('payload', sa.JSON()),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    )
    op.create_index('ix_audit_logs_pharmacy_id', 'audit_logs', ['pharmacy_id'])
    op.create_index('ix_audit_logs_actor_id', 'audit_logs', ['actor_id'])
    op.create_index('ix_audit_logs_action', 'audit_logs', ['action'])
    op.create_index('ix_audit_logs_entity_id', 'audit_logs', ['entity_id'])
    op.create_index('ix_audit_logs_created_at', 'audit_logs', ['created_at'])

    op.create_table('medicine_match_reviews',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('pharmacy_id', sa.String(length=36), sa.ForeignKey('pharmacies.id', ondelete='CASCADE'), nullable=False),
        sa.Column('ingest_log_id', sa.String(length=36), sa.ForeignKey('ingest_logs.id', ondelete='SET NULL')),
        sa.Column('raw_name', sa.String(length=255), nullable=False),
        sa.Column('normalized_name', sa.String(length=255), nullable=False),
        sa.Column('strength', sa.String(length=100)),
        sa.Column('dosage_form', sa.String(length=100)),
        sa.Column('candidates', sa.JSON()),
        sa.Column('status', sa.String(length=20), nullable=False, server_default='NEEDS_REVIEW'),
        sa.Column('resolved_medicine_id', sa.String(length=36), sa.ForeignKey('medicine_master.id', ondelete='SET NULL')),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('resolved_at', sa.DateTime(timezone=True)),
    )
    op.create_index('ix_match_reviews_pharmacy_id', 'medicine_match_reviews', ['pharmacy_id'])
    op.create_index('ix_match_reviews_ingest_log_id', 'medicine_match_reviews', ['ingest_log_id'])
    op.create_index('ix_match_reviews_normalized_name', 'medicine_match_reviews', ['normalized_name'])
    op.create_index('ix_match_reviews_status', 'medicine_match_reviews', ['status'])

    op.create_table('mock_prescriptions',
        sa.Column('id', sa.String(length=36), primary_key=True),
        sa.Column('prescription_code', sa.String(length=100), nullable=False),
        sa.Column('payload', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
    )
    op.create_index('ix_mock_prescriptions_code', 'mock_prescriptions', ['prescription_code'], unique=True)


def downgrade() -> None:
    for t in ['mock_prescriptions','medicine_match_reviews','audit_logs','ingest_logs','feedback','search_events','sales_daily','stock_batches','medicine_aliases','medicine_master','pharmacy_api_keys','pharmacy_users','pharmacies','users']:
        op.drop_table(t)
