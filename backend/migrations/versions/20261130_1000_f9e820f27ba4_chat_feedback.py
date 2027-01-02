"""Persist per-message chat feedback."""
import sqlalchemy as sa
from alembic import op

revision = "f9e820f27ba4"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade():
    if not sa.inspect(op.get_bind()).has_table("chat_feedback"):
        op.create_table(
            "chat_feedback",
            sa.Column("session_id", sa.String(36), sa.ForeignKey("chat_sessions.id", ondelete="CASCADE"), primary_key=True),
            sa.Column("user_id", sa.String(36), primary_key=True),
            sa.Column("message_id", sa.String(36), primary_key=True),
            sa.Column("rating", sa.String(4), nullable=False),
            sa.Column("comment", sa.Text()),
            sa.Column("created_at", sa.DateTime(), nullable=False),
        )


def downgrade():
    op.drop_table("chat_feedback")
