"""Access rights are enforced by Postgres row-level security, tested against the real database."""

import psycopg
import pytest

from agentplatform.config import settings
from agentplatform.db import as_groups

try:
    psycopg.connect(settings.reader_database_url, connect_timeout=2).close()
except psycopg.OperationalError:
    pytest.skip("database not running", allow_module_level=True)


def slugs(groups, user=""):
    with as_groups(groups, user) as conn:
        return {r[0] for r in conn.execute("SELECT slug FROM documents")}


def chunk_docs(groups):
    with as_groups(groups) as conn:
        return {
            r[0] for r in conn.execute("SELECT d.slug FROM chunks c JOIN documents d ON d.id = c.document_id")
        }


def test_no_groups_sees_nothing():
    assert slugs([]) == set()
    assert chunk_docs([]) == set()


def test_all_staff_sees_only_handbook_pages():
    seen = slugs(["all-staff"])
    assert "handbook-leave" in seen and "it-security" in seen
    assert not seen & {"hr-salary-bands", "exec-acquisition", "finance-budget", "eng-deploy"}


@pytest.mark.parametrize(
    "group,allowed,denied",
    [
        ("hr", "hr-salary-bands", "exec-acquisition"),
        ("engineering", "eng-deploy", "hr-salary-bands"),
        ("finance", "finance-vendors", "sales-accounts"),
        ("sales", "sales-accounts", "finance-vendors"),
        ("exec", "exec-acquisition", "hr-salary-bands"),
    ],
)
def test_group_boundaries(group, allowed, denied):
    seen = chunk_docs(["all-staff", group])
    assert allowed in seen
    assert denied not in seen


def test_shared_documents():
    assert "finance-budget" in slugs(["exec"]) and "finance-budget" in slugs(["finance"])
    assert "sales-pricing" in slugs(["exec"]) and "sales-pricing" in slugs(["sales"])


def test_setting_does_not_leak_between_transactions():
    with as_groups(["all-staff", "hr"]) as conn:
        assert (
            conn.execute("SELECT count(*) FROM documents WHERE slug = 'hr-salary-bands'").fetchone()[0] == 1
        )
    assert "hr-salary-bands" not in slugs(["all-staff"])  # same pool, next transaction


def test_reader_cannot_write_documents():
    with pytest.raises(psycopg.errors.InsufficientPrivilege), as_groups(["exec"]) as conn:
        conn.execute("UPDATE documents SET allowed_groups = '{all-staff}'")


def test_tickets_only_visible_to_their_owner():
    with as_groups(["all-staff"], "alice") as conn:
        conn.execute("""INSERT INTO tickets (created_by, category, title, body, idempotency_key)
                        VALUES ('alice', 'software', 'Need Docker Desktop', 'for builds', 'test-rls-1')
                        ON CONFLICT (idempotency_key) DO NOTHING""")
    with as_groups(["all-staff"], "bob") as conn:
        assert (
            conn.execute("SELECT count(*) FROM tickets WHERE idempotency_key = 'test-rls-1'").fetchone()[0]
            == 0
        )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("""INSERT INTO tickets (created_by, category, title, body, idempotency_key)
                            VALUES ('alice', 'other', 'Spoofed ticket', 'x', 'test-rls-2')""")
