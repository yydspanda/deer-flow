"""Durable Trace selection, daily admission and remote tracking."""

import sqlalchemy as sa
from alembic import op

revision = "0034_trace_investigations"
down_revision = "0033_pattern_revisions"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "soc_trace_investigations",
        sa.Column("investigation_id", sa.String(64), primary_key=True),
        sa.Column("scope", sa.String(256), nullable=False),
        sa.Column("business_key", sa.String(64), nullable=False),
        sa.Column("run_id", sa.String(64), nullable=False),
        sa.Column("admitted_day", sa.String(10)),
        sa.Column("remote_active", sa.Boolean(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("record_payload", sa.JSON(), nullable=False),
        sa.UniqueConstraint("scope", "run_id", name="uq_soc_trace_scope_run"),
        sa.UniqueConstraint("scope", "business_key", name="uq_soc_trace_scope_business"),
    )
    op.create_index("ix_soc_trace_daily", "soc_trace_investigations", ["scope", "admitted_day"])
    op.create_index("ix_soc_trace_in_flight", "soc_trace_investigations", ["scope", "remote_active"])


def downgrade():
    op.drop_table("soc_trace_investigations")
