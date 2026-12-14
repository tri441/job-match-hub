from alembic import op

revision, down_revision = "0005", "0004"


def upgrade():
    op.execute("ALTER TABLE users ADD COLUMN locked boolean NOT NULL DEFAULT false")
    op.execute("ALTER TABLE jobs ADD COLUMN hidden boolean NOT NULL DEFAULT false")
    op.execute("""CREATE TABLE job_reports (id serial PRIMARY KEY,
        job_id integer NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
        reporter_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        reason varchar(20) NOT NULL, detail varchar(1000) NOT NULL, status varchar(10) NOT NULL DEFAULT 'open',
        created_at timestamptz NOT NULL DEFAULT now(), UNIQUE (job_id, reporter_id))""")


def downgrade():
    op.execute("DROP TABLE job_reports")
    op.execute("ALTER TABLE jobs DROP COLUMN hidden")
    op.execute("ALTER TABLE users DROP COLUMN locked")
