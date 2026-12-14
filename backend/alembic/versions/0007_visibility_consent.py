from alembic import op

revision, down_revision = "0007", "0006"


def upgrade():
    op.execute("ALTER TABLE profiles ADD COLUMN visibility_consented_at timestamptz")
    # Earlier ticks were given without the full notice, so everyone starts opted out.
    op.execute("""UPDATE profiles SET data = jsonb_set(data::jsonb, '{visible_to_employers}', 'false')::json""")


def downgrade():
    op.execute("ALTER TABLE profiles DROP COLUMN visibility_consented_at")
