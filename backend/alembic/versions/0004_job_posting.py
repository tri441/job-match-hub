from alembic import op

revision, down_revision = "0004", "0003"


def upgrade():
    op.execute("ALTER TABLE users ADD COLUMN employer_verified boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE jobs ADD COLUMN status varchar(10) NOT NULL DEFAULT 'open'")
    # Keep the demo employer's sample jobs visible to candidates.
    op.execute("UPDATE users SET employer_verified = true WHERE email = 'employer@example.com' AND role = 'employer'")


def downgrade():
    op.execute("ALTER TABLE jobs DROP COLUMN status")
    op.execute("ALTER TABLE users DROP COLUMN employer_verified")
