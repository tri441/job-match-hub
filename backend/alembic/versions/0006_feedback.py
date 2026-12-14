from alembic import op

revision, down_revision = "0006", "0005"


def upgrade():
    op.execute("""CREATE TABLE feedback (id serial PRIMARY KEY,
        user_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        rating smallint NOT NULL CHECK (rating BETWEEN 1 AND 5), topic varchar(20) NOT NULL,
        comment varchar(2000) NOT NULL, created_at timestamptz NOT NULL DEFAULT now())""")


def downgrade():
    op.execute("DROP TABLE feedback")
