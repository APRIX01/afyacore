"""Account security tests: two-step sign-in, recovery codes, staff resets and password reset links.

Run against a throwaway PostgreSQL database:
    TEST_DATABASE_URL=postgresql://postgres@localhost:5432/afya_test python -m pytest tests -q
"""
import io
import json
import os
import re
import sys
import uuid
from http import cookies
from pathlib import Path

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL", "")
if not TEST_DB:
    pytest.skip("Set TEST_DATABASE_URL to a throwaway PostgreSQL database to run these tests.", allow_module_level=True)

os.environ.update({
    "DATABASE_URL": TEST_DB,
    "AFYA_SECRET_KEY": "test-secret-key-that-is-long-enough-1234567890",
    "AFYA_COOKIE_SECURE": "false",
    "AFYA_BOOTSTRAP_FACILITY_CODE": "TEST-01",
    "AFYA_BOOTSTRAP_FACILITY_NAME": "Test Clinic",
    "AFYA_BOOTSTRAP_EMAIL": "admin@test.example",
    "AFYA_BOOTSTRAP_PASSWORD": "Initial-password-123",
    "AFYA_PUBLIC_URL": "https://clinic.example",
    "EMAIL_PROVIDER": "stub",
    "AFYA_DEMO_CONTENT": "false",
})
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app  # noqa: E402

PASSWORD = "Strong-password-2026"


class Client:
    def __init__(self):
        self.jar = {}
        self.csrf = ""

    def call(self, method, path, data=None, ip="10.0.0.1"):
        body = b"" if data is None else json.dumps(data).encode()
        environ = {
            "REQUEST_METHOD": method, "PATH_INFO": path, "CONTENT_LENGTH": str(len(body)),
            "wsgi.input": io.BytesIO(body), "wsgi.url_scheme": "http", "REMOTE_ADDR": ip,
            "HTTP_COOKIE": "; ".join(k + "=" + v for k, v in self.jar.items()), "HTTP_X_CSRF_TOKEN": self.csrf,
        }
        captured = {}

        def start_response(status, headers):
            captured["status"] = int(status.split()[0])
            captured["headers"] = headers
        payload = b"".join(app.application(environ, start_response))
        for name, value in captured["headers"]:
            if name == "Set-Cookie":
                jar = cookies.SimpleCookie()
                jar.load(value)
                for key, morsel in jar.items():
                    if morsel["max-age"] == "0":
                        self.jar.pop(key, None)
                    else:
                        self.jar[key] = morsel.value
        result = json.loads(payload) if payload else {}
        if isinstance(result, dict) and result.get("csrfToken"):
            self.csrf = result["csrfToken"]
        return captured["status"], result

    def login(self, email, password, facility="TEST-01"):
        self.call("GET", "/api/session")
        return self.call("POST", "/api/login", {"facility_code": facility, "email": email, "password": password})


def code_for(secret, offset=0):
    return app.totp_code(secret.replace(" ", ""), app.totp_current_step() + offset)


@pytest.fixture(scope="module", autouse=True)
def database():
    with app.connect() as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
    app.initialize()
    yield


def add_staff(admin, email, role="nurse"):
    status, result = admin.call("POST", "/api/users", {"name": "Staff " + email, "email": email, "role": role,
                                                       "temporary_password": "Temporary-pass-99"})
    assert status == 201, result
    c = Client()
    c.login(email, "Temporary-pass-99")
    assert c.call("POST", "/api/me/password", {"current_password": "Temporary-pass-99", "new_password": PASSWORD})[0] == 200
    return c, result["staff"]["id"]


def enable_mfa(c):
    status, setup = c.call("POST", "/api/me/mfa/setup", {})
    assert status == 200 and setup["uri"].startswith("otpauth://totp/") and setup["qr"].startswith("data:image/svg+xml")
    assert c.call("POST", "/api/me/mfa/enable", {"code": "000000" if code_for(setup["secret"]) != "000000" else "111111"})[0] == 400
    status, enabled = c.call("POST", "/api/me/mfa/enable", {"code": code_for(setup["secret"], -1)})
    assert status == 200 and len(enabled["recoveryCodes"]) == 10
    return setup["secret"], enabled["recoveryCodes"]


def test_two_step_sign_in_with_app_code_and_recovery_code():
    nurse, _ = add_staff(admin_session(), "nurse1@test.example")
    secret, recovery = enable_mfa(nurse)
    assert nurse.call("GET", "/api/me/security")[1]["mfaEnabled"] is True

    c = Client()
    status, result = c.login("nurse1@test.example", PASSWORD)
    assert status == 200 and result == {"mfa_required": True, "challenge": result["challenge"]}
    assert c.call("GET", "/api/bootstrap")[0] == 401  # no session yet
    status, wrong = c.call("POST", "/api/login/mfa", {"challenge": result["challenge"], "code": "12345"})
    assert status == 400 and wrong["mfaRetry"] is True
    # The code used during setup (step -1) cannot be replayed; the current one works.
    status, ok = c.call("POST", "/api/login/mfa", {"challenge": result["challenge"], "code": code_for(secret)})
    assert status == 200 and ok["user"]["mfa_enabled"] is True
    assert c.call("GET", "/api/bootstrap")[0] == 200
    # Same code again is a replay and fails.
    d = Client()
    _, again = d.login("nurse1@test.example", PASSWORD)
    assert d.call("POST", "/api/login/mfa", {"challenge": again["challenge"], "code": code_for(secret)})[0] == 400
    # A recovery code works once.
    assert d.call("POST", "/api/login/mfa", {"challenge": again["challenge"], "code": recovery[0].upper()})[0] == 200
    e = Client()
    _, third = e.login("nurse1@test.example", PASSWORD)
    assert e.call("POST", "/api/login/mfa", {"challenge": third["challenge"], "code": recovery[0]})[0] == 400


def test_challenge_locks_after_five_wrong_codes():
    c = Client()
    _, result = c.login("nurse1@test.example", PASSWORD)
    for _ in range(5):
        c.call("POST", "/api/login/mfa", {"challenge": result["challenge"], "code": "999999"})
    assert c.call("POST", "/api/login/mfa", {"challenge": result["challenge"], "code": "999999"})[0] == 401


_admin = {}


def admin_session():
    if "c" not in _admin:
        c = Client()
        status, result = c.login("admin@test.example", "Initial-password-123")
        if status == 200 and result.get("user", {}).get("must_change_password"):
            c.call("POST", "/api/me/password", {"current_password": "Initial-password-123", "new_password": PASSWORD})
        else:
            c = Client()
            c.login("admin@test.example", PASSWORD)
        _admin["c"] = c
    return _admin["c"]


def test_facility_can_require_two_step_sign_in():
    admin = admin_session()
    clerk, _ = add_staff(admin, "clerk@test.example", "receptionist")
    assert admin.call("PATCH", "/api/facility/security", {"mfa_required": True})[0] == 409  # admin has no MFA yet
    admin_secret, _ = enable_mfa(admin)
    assert admin.call("PATCH", "/api/facility/security", {"mfa_required": True})[0] == 200
    status, session = clerk.call("GET", "/api/session")
    assert session["user"]["must_setup_mfa"] is True
    assert clerk.call("GET", "/api/bootstrap")[0] == 403
    enable_mfa(clerk)
    assert clerk.call("GET", "/api/bootstrap")[0] == 200
    assert clerk.call("POST", "/api/me/mfa/disable", {"current_password": PASSWORD})[0] == 409
    assert admin.call("PATCH", "/api/facility/security", {"mfa_required": False})[0] == 200
    assert clerk.call("POST", "/api/me/mfa/disable", {"current_password": "wrong-password-1"})[0] == 400
    assert clerk.call("POST", "/api/me/mfa/disable", {"current_password": PASSWORD})[0] == 200


def test_admin_resets_staff_password_and_two_step():
    admin = admin_session()
    staff, staff_id = add_staff(admin, "lab@test.example", "laboratory")
    enable_mfa(staff)
    status, reset = admin.call("POST", "/api/users/" + staff_id + "/password-reset", {})
    assert status == 200 and len(reset["temporary_password"]) >= 14
    assert staff.call("GET", "/api/bootstrap")[0] == 401  # old session revoked
    assert admin.call("POST", "/api/users/" + staff_id + "/mfa-reset", {})[0] == 200
    c = Client()
    status, result = c.login("lab@test.example", reset["temporary_password"])
    assert status == 200 and result["user"]["must_change_password"] is True  # no MFA step after the reset
    me = admin.call("GET", "/api/session")[1]["user"]["id"]
    assert admin.call("POST", "/api/users/" + me + "/password-reset", {})[0] == 409
    assert admin.call("POST", "/api/users/" + str(uuid.uuid4()) + "/password-reset", {})[0] == 404
    assert staff.call("POST", "/api/users/" + me + "/password-reset", {})[0] in (401, 403)


def test_forgot_password_link(monkeypatch):
    sent = []
    monkeypatch.setattr(app, "send_email", lambda to, subject, text: sent.append((to, text)) or True)
    admin = admin_session()
    add_staff(admin, "pharm@test.example", "pharmacist")
    c = Client()
    c.call("GET", "/api/session")
    status, reply = c.call("POST", "/api/password/forgot", {"facility_code": "TEST-01", "email": "nobody@test.example"})
    assert status == 200 and reply["ok"] and not sent
    status, reply = c.call("POST", "/api/password/forgot", {"facility_code": "test-01", "email": "PHARM@test.example"})
    assert status == 200 and len(sent) == 1
    token = re.search(r"#reset=([\w-]+)", sent[0][1]).group(1)
    assert sent[0][1].count("https://clinic.example/#reset=") == 1
    assert c.call("POST", "/api/password/reset", {"token": token, "new_password": "short"})[0] == 400
    assert c.call("POST", "/api/password/reset", {"token": token, "new_password": "Brand-new-password-7"})[0] == 200
    assert c.call("POST", "/api/password/reset", {"token": token, "new_password": "Another-password-88"})[0] == 400
    assert Client().login("pharm@test.example", "Brand-new-password-7")[0] == 200
    # Without the sign-in page's CSRF cookie the request is refused.
    assert Client().call("POST", "/api/password/forgot", {"facility_code": "TEST-01", "email": "pharm@test.example"})[0] == 403


def test_forgot_password_is_rate_limited(monkeypatch):
    monkeypatch.setattr(app, "send_email", lambda *a: True)
    c = Client()
    c.call("GET", "/api/session")
    codes = [c.call("POST", "/api/password/forgot", {"facility_code": "TEST-01", "email": "limit@test.example"}, ip="10.9.9.9")[0]
             for _ in range(4)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429
