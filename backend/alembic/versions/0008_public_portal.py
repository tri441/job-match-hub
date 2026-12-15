from alembic import op

revision, down_revision = "0008", "0007"


def upgrade():
    op.execute("ALTER TABLE jobs ADD COLUMN deadline date, ADD COLUMN contact_email varchar(254), "
               "ADD COLUMN contact_phone varchar(20) NOT NULL DEFAULT ''")
    # Fake demo values for the sample postings.
    op.execute("""UPDATE jobs SET deadline = current_date + 180, contact_email = 'tuyendung@example.com',
        contact_phone = '0900 000 000' WHERE employer_id IN (SELECT id FROM users WHERE email = 'employer@example.com')""")


def downgrade():
    op.execute("ALTER TABLE jobs DROP COLUMN deadline, DROP COLUMN contact_email, DROP COLUMN contact_phone")
