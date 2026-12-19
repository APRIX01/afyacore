"""Tamper-evident audit trail tests. Uses the same throwaway database settings as test_account_security."""
import pytest

import test_account_security as base  # noqa: F401  (sets up the environment and skips without TEST_DATABASE_URL)
from test_account_security import Client, admin_session, app


@pytest.fixture(scope="module", autouse=True)
def fresh_database():
    with app.connect() as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
    app.initialize()
    base._admin.clear()
    yield


def facility_id():
    with app.connect() as conn:
        return conn.execute("SELECT id FROM facilities WHERE code='TEST-01'").fetchone()["id"]


def test_chain_verifies_and_rows_cannot_be_changed():
    admin = admin_session()
    admin.call("GET", "/api/bootstrap")
    status, result = admin.call("GET", "/api/audit/verify")
    assert status == 200 and result["ok"] and result["checked"] >= 3
    with app.connect() as conn:
        conn.execute("UPDATE audit_logs SET action='edited' WHERE facility_id=%s", (facility_id(),))
        conn.execute("DELETE FROM audit_logs WHERE facility_id=%s", (facility_id(),))
        left = conn.execute("SELECT count(*) AS n FROM audit_logs WHERE action='edited'").fetchone()["n"]
    assert left == 0
    assert admin.call("GET", "/api/audit/verify")[1]["ok"]


def test_chain_detects_a_change_made_around_the_rules():
    admin = admin_session()
    with app.connect() as conn:
        # Someone with database owner rights drops the protection and edits an old event.
        conn.execute("ALTER TABLE audit_logs DISABLE RULE audit_logs_no_update")
        conn.execute("UPDATE audit_logs SET entity_id='forged' WHERE facility_id=%s AND chain_seq=2", (facility_id(),))
        conn.execute("ALTER TABLE audit_logs ENABLE RULE audit_logs_no_update")
    status, result = admin.call("GET", "/api/audit/verify")
    assert status == 200 and result["ok"] is False and result["problem"]["seq"] == 2


def test_staff_without_admin_rights_cannot_verify():
    nurse = Client()
    assert nurse.call("GET", "/api/audit/verify")[0] == 401
