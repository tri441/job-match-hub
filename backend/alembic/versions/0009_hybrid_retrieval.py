from alembic import op

revision, down_revision = "0009", "0008"


def upgrade():
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")

    # PostgreSQL built-in unaccent(text) is STABLE; wrapping it with regdictionary makes it IMMUTABLE for indexing.
    op.execute("""
        CREATE OR REPLACE FUNCTION public.f_unaccent(text)
        RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT AS $$
            SELECT lower(translate(public.unaccent('public.unaccent'::regdictionary, $1), 'đĐ', 'dd'))
        $$
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.job_skills_text(skills json)
        RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
            SELECT coalesce(string_agg(elem, ' '), '')
            FROM json_array_elements_text(
                CASE WHEN skills IS NOT NULL AND json_typeof(skills) = 'array' THEN skills ELSE '[]'::json END
            ) AS elem
        $$
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.job_fts_vector(title text, company text, skills json, description text)
        RETURNS tsvector
        LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
            SELECT
                setweight(to_tsvector('simple', public.f_unaccent(coalesce(title, ''))), 'A') ||
                setweight(to_tsvector('simple', public.f_unaccent(public.job_skills_text(skills))), 'A') ||
                setweight(to_tsvector('simple', public.f_unaccent(coalesce(company, ''))), 'B') ||
                setweight(to_tsvector('simple', public.f_unaccent(coalesce(description, ''))), 'C')
        $$
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION public.job_trgm_text(title text, company text, skills json)
        RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
            SELECT public.f_unaccent(
                coalesce(title, '') || ' ' ||
                coalesce(company, '') || ' ' ||
                public.job_skills_text(skills)
            )
        $$
    """)

    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_jobs_fts_gin
            ON jobs USING gin (public.job_fts_vector(title, company, skills, description))
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_jobs_trgm_gin
            ON jobs USING gin (public.job_trgm_text(title, company, skills) gin_trgm_ops)
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_jobs_open_listing
            ON jobs (status, hidden, deadline, employer_id, id DESC)
    """)

    # Partial expression indexes preserve untyped vector storage for other models and skip non-768-dim test fakes.
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_job_embeddings_hnsw_e5_768
            ON job_embeddings USING hnsw ((embedding::vector(768)) vector_cosine_ops)
            WHERE model = 'intfloat/multilingual-e5-base' AND vector_dims(embedding) = 768
    """)
    op.execute("""
        CREATE INDEX IF NOT EXISTS ix_profile_embeddings_hnsw_e5_768
            ON profile_embeddings USING hnsw ((embedding::vector(768)) vector_cosine_ops)
            WHERE model = 'intfloat/multilingual-e5-base' AND vector_dims(embedding) = 768
    """)


def downgrade():
    op.execute("DROP INDEX IF EXISTS ix_profile_embeddings_hnsw_e5_768")
    op.execute("DROP INDEX IF EXISTS ix_job_embeddings_hnsw_e5_768")
    op.execute("DROP INDEX IF EXISTS ix_jobs_open_listing")
    op.execute("DROP INDEX IF EXISTS ix_jobs_trgm_gin")
    op.execute("DROP INDEX IF EXISTS ix_jobs_fts_gin")
    op.execute("DROP FUNCTION IF EXISTS public.job_trgm_text(text, text, json)")
    op.execute("DROP FUNCTION IF EXISTS public.job_fts_vector(text, text, json, text)")
    op.execute("DROP FUNCTION IF EXISTS public.job_skills_text(json)")
    op.execute("DROP FUNCTION IF EXISTS public.f_unaccent(text)")
