from alembic import op

revision, down_revision = "0002", "0001"

USER = "user_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE"


def upgrade():
    op.execute(f"CREATE TABLE profiles ({USER} PRIMARY KEY, data json NOT NULL)")
    op.execute(f"CREATE TABLE cv_uploads ({USER} PRIMARY KEY, path varchar NOT NULL, status varchar NOT NULL, draft json, error varchar)")
    op.execute(f"CREATE TABLE profile_embeddings ({USER} PRIMARY KEY, model varchar NOT NULL, embedding vector(768) NOT NULL)")


def downgrade():
    op.execute("DROP TABLE profile_embeddings, cv_uploads, profiles")
