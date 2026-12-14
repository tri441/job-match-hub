from alembic import op

revision, down_revision = "0003", "0002"

USER = "user_id integer NOT NULL REFERENCES users(id) ON DELETE CASCADE"
JOB = "job_id integer NOT NULL REFERENCES jobs(id) ON DELETE CASCADE"


def upgrade():
    # Untyped vector: models with other dimensions (e.g. BGE-M3) need no new migration.
    op.execute("ALTER TABLE profile_embeddings ALTER COLUMN embedding TYPE vector")
    op.execute(f"CREATE TABLE job_embeddings ({JOB} PRIMARY KEY, model varchar NOT NULL, embedding vector NOT NULL)")
    op.execute(f"CREATE TABLE saved_jobs ({USER}, {JOB}, PRIMARY KEY (user_id, job_id))")
    op.execute(f"CREATE TABLE job_views (id serial PRIMARY KEY, {USER}, {JOB})")


def downgrade():
    op.execute("DROP TABLE job_views, saved_jobs, job_embeddings")
