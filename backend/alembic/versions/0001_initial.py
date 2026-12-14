import sqlalchemy as sa
from alembic import op

revision, down_revision = "0001", None


def col(name, type_, **kw):
    return sa.Column(name, type_, nullable=kw.pop("nullable", False), **kw)


def fk(name):
    return sa.Column(name, sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False)


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table("users", col("id", sa.Integer, primary_key=True), col("email", sa.String(254), unique=True),
                    col("password_hash", sa.String), col("role", sa.String(10)), col("verified", sa.Boolean),
                    col("consented_at", sa.DateTime(timezone=True), nullable=True))
    op.create_table("tokens", col("hash", sa.String(64), primary_key=True), fk("user_id"), col("kind", sa.String(10)),
                    col("expires_at", sa.DateTime(timezone=True)), col("used", sa.Boolean))
    op.create_table("jobs", col("id", sa.Integer, primary_key=True), fk("employer_id"), col("title", sa.String),
                    col("company", sa.String), col("location", sa.String), col("salary_million_vnd", sa.Integer),
                    col("min_years", sa.Integer), col("skills", sa.JSON), col("description", sa.String))


def downgrade():
    for table in ("jobs", "tokens", "users"):
        op.drop_table(table)
