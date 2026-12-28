"""Exact assistant history, and indexes that keep deleting people fast.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-28
"""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        -- json keeps the text as written; jsonb reorders keys, which breaks prompt caching.
        ALTER TABLE assistant_conversations ALTER COLUMN messages TYPE json USING messages::json;
        CREATE INDEX ix_appointment_events_actor_id ON appointment_events (actor_id);
        CREATE INDEX ix_appointments_cancelled_by ON appointments (cancelled_by);
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP INDEX ix_appointments_cancelled_by;
        DROP INDEX ix_appointment_events_actor_id;
        ALTER TABLE assistant_conversations ALTER COLUMN messages TYPE jsonb USING messages::jsonb;
        """
    )
