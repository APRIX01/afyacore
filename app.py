"""AFYACORE WSGI application: tenant-scoped HMIS API and static client."""
from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, time, timedelta
from http import cookies
from pathlib import Path
from urllib.parse import parse_qs
from zoneinfo import ZoneInfo

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent
DATABASE_URL = os.environ.get("DATABASE_URL", "")
SECRET_KEY = os.environ.get("AFYA_SECRET_KEY", "")
TZ = ZoneInfo(os.environ.get("AFYA_TIMEZONE", "Africa/Nairobi"))
COOKIE_SECURE = os.environ.get("AFYA_COOKIE_SECURE", "true").lower() == "true"
SESSION_COOKIE = "__Host-afyacore_session" if COOKIE_SECURE else "afycore_session"
PRE_CSRF_COOKIE = "__Host-afyacore_pre_csrf" if COOKIE_SECURE else "afycore_pre_csrf"
SESSION_HOURS = 8
MAX_BODY = 1_000_000
LOG = logging.getLogger("afycore")

ROLE_LABELS = {
    "facility_admin": "Facility administrator",
    "receptionist": "Receptionist",
    "clinician": "Clinician",
    "nurse": "Nurse / triage officer",
    "laboratory": "Laboratory staff",
    "pharmacist": "Pharmacist",
    "cashier": "Cashier / accounts",
    "procurement": "Store / procurement",
}
ROUTES = {
    "facility_admin": ["overview","patients","appointments","clinical","mch","billing","claims","pharmacy","stock","laboratory","continuity","referrals","mesh","communications","reports","moh","staff","settings"],
    "receptionist": ["overview","patients","appointments","communications"],
    "clinician": ["overview","patients","appointments","clinical","mch","laboratory","continuity","referrals","mesh","reports","moh"],
    "nurse": ["overview","patients","appointments","clinical","mch","continuity","referrals","mesh","reports","moh"],
    "laboratory": ["overview","patients","laboratory"],
    "pharmacist": ["overview","patients","pharmacy","stock"],
    "cashier": ["overview","patients","billing","claims","reports"],
    "procurement": ["overview","pharmacy","stock","reports"],
}
ACCESS = {
    "patients.read": set(ROLE_LABELS),
    "patients.full": {"facility_admin","clinician","nurse"},
    "patients.create": {"facility_admin","receptionist"},
    "appointments.read": {"facility_admin","receptionist","clinician","nurse"},
    "appointments.write": {"facility_admin","receptionist","nurse"},
    "appointments.waitlist": {"facility_admin","receptionist","nurse"},
    "clinical.read": {"facility_admin","clinician","nurse"},
    "clinical.write": {"facility_admin","clinician"},
    "billing.read": {"facility_admin","cashier"},
    "billing.write": {"facility_admin","cashier"},
    "pharmacy.read": {"facility_admin","pharmacist","procurement"},
    "pharmacy.write": {"facility_admin","pharmacist","procurement"},
    "pharmacy.dispense": {"facility_admin","pharmacist"},
    "pharmacy.adjust": {"facility_admin","pharmacist","procurement"},
    "prescriptions.read": {"facility_admin","clinician","nurse","pharmacist"},
    "prescriptions.create": {"facility_admin","clinician"},
    "prescriptions.dispense": {"facility_admin","pharmacist"},
    "labs.read": {"facility_admin","clinician","laboratory"},
    "labs.request": {"facility_admin","clinician"},
    "labs.result": {"facility_admin","laboratory"},
    "labs.review": {"facility_admin","clinician"},
    "staff.read": {"facility_admin"},
    "staff.write": {"facility_admin"},
    "reports.read": {"facility_admin","clinician","nurse","cashier","procurement"},
    "continuity.read": {"facility_admin","clinician","nurse"},
    "continuity.write": {"facility_admin","clinician","nurse"},
    "referrals.read": {"facility_admin","clinician","nurse"},
    "referrals.write": {"facility_admin","clinician","nurse"},
    "patient.share": {"facility_admin","clinician","nurse"},
    "facilities.partner.write": {"facility_admin"},
    "communications.read": {"facility_admin","receptionist"},
    "communications.write": {"facility_admin","receptionist"},
    "prescriptions.safety_review": {"facility_admin","pharmacist"},
    "settings.write": {"facility_admin"},
    "mpesa.request": {"facility_admin","cashier"},
    "mpesa.simulate": {"facility_admin"},
    "integrations.manage": {"facility_admin"},
    "claims.read": {"facility_admin","cashier"},
    "claims.write": {"facility_admin","cashier"},
    "sha.eligibility": {"facility_admin","receptionist","cashier"},
    "sms.send": {"facility_admin","receptionist"},
    "reports.moh": {"facility_admin","clinician","nurse"},
    "triage.write": {"facility_admin","receptionist","nurse","clinician"},
    "queue.call": {"facility_admin","receptionist","nurse","clinician"},
    "queue.display.manage": {"facility_admin"},
    "mch.read": {"facility_admin","clinician","nurse"},
    "mch.write": {"facility_admin","clinician","nurse"},
}
SHA_VIEW_ROLES = {"facility_admin","receptionist","cashier","clinician","nurse"}
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/welcome": ("landing.html", "text/html; charset=utf-8"),
    "/landing.css": ("landing.css", "text/css; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/premium.css": ("premium.css", "text/css; charset=utf-8"),
    "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json; charset=utf-8"),
    "/sw.js": ("sw.js", "text/javascript; charset=utf-8"),
    "/queue-display": ("queue-display.html", "text/html; charset=utf-8"),
    "/queue-display.js": ("queue-display.js", "text/javascript; charset=utf-8"),
    "/assets/AFYACORE-logo.webp": ("assets/AFYACORE-logo.webp", "image/webp"),
    "/assets/afyacore-mark.svg": ("assets/afyacore-mark.svg", "image/svg+xml"),
    "/assets/dashboard-healthcare.svg": ("assets/dashboard-healthcare.svg", "image/svg+xml"),
    "/assets/appointment-empty.svg": ("assets/appointment-empty.svg", "image/svg+xml"),
    "/assets/fonts/montserrat-latin.woff2": ("assets/fonts/montserrat-latin.woff2", "font/woff2"),
    "/assets/fonts/instrument-serif-italic-latin.woff2": ("assets/fonts/instrument-serif-italic-latin.woff2", "font/woff2"),
}


class HttpError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def now_local() -> datetime:
    return datetime.now(TZ)


def connect():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, connect_timeout=8)


def password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return "pbkdf2_sha256$600000$" + base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(digest).decode()


def password_matches(password: str, encoded: str) -> bool:
    try:
        scheme, iterations, salt, expected = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.urlsafe_b64decode(salt), int(iterations))
        return hmac.compare_digest(base64.urlsafe_b64encode(actual).decode(), expected)
    except (ValueError, TypeError):
        return False


def validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < 14 or len(password) > 128:
        raise HttpError(400, "Password must be between 14 and 128 characters.")
    if password.strip() != password or not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise HttpError(400, "Password must contain letters and numbers and cannot begin or end with spaces.")


def load_cookie(environ, name):
    jar = cookies.SimpleCookie()
    try:
        jar.load(environ.get("HTTP_COOKIE", ""))
        return jar[name].value if name in jar else ""
    except cookies.CookieError:
        return ""


def cookie_header(name, value, max_age, http_only):
    parts = [name + "=" + value, "Path=/", "SameSite=Strict", "Max-Age=" + str(max_age)]
    if COOKIE_SECURE:
        parts.append("Secure")
    if http_only:
        parts.append("HttpOnly")
    return "; ".join(parts)


def hash_token(token: str) -> str:
    return hmac.new(SECRET_KEY.encode(), token.encode(), hashlib.sha256).hexdigest()


def client_ip(environ):
    candidate = environ.get("HTTP_X_REAL_IP") or environ.get("REMOTE_ADDR", "")
    try:
        return str(ipaddress.ip_address(candidate))
    except ValueError:
        return None


def get_auth(conn, environ):
    raw = load_cookie(environ, SESSION_COOKIE)
    if not raw:
        return None
    return conn.execute(
        """SELECT s.id_hash,s.user_id,s.facility_id,s.csrf_token,s.expires_at,
                  u.email,u.full_name,u.role,u.department,u.is_active,u.must_change_password,u.password_hash,u.totp_enabled_at,
                  f.code AS facility_code,f.name AS facility_name,f.mfa_required
           FROM sessions s JOIN users u ON u.id=s.user_id
           JOIN facilities f ON f.id=s.facility_id
           WHERE s.id_hash=%s AND s.revoked_at IS NULL AND s.expires_at>now()
             AND u.is_active=TRUE AND u.facility_id=s.facility_id""",
        (hash_token(raw),),
    ).fetchone()


def require_auth(auth):
    if not auth:
        raise HttpError(401, "Sign in to continue.")
    if auth["must_change_password"]:
        raise HttpError(403, "Change your temporary password before continuing.")
    if auth.get("mfa_required") and not auth.get("totp_enabled_at"):
        raise HttpError(403, "Set up two-step sign-in before continuing.")


def require_permission(auth, permission):
    require_auth(auth)
    if auth["role"] not in ACCESS.get(permission, set()):
        raise HttpError(403, "Your account does not have permission for this action.")


def read_json(environ):
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        raise HttpError(400, "Invalid request size.")
    if length < 0 or length > MAX_BODY:
        raise HttpError(413, "Request is too large.")
    raw = environ["wsgi.input"].read(length) if length else b"{}"
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HttpError(400, "Request body must be valid JSON.")
    if not isinstance(data, dict):
        raise HttpError(400, "Request body must be a JSON object.")
    return data


def required_text(data, field, label, maximum=240):
    value = data.get(field)
    if not isinstance(value, str) or not value.strip():
        raise HttpError(400, label + " is required.")
    value = value.strip()
    if len(value) > maximum:
        raise HttpError(400, label + " is too long.")
    return value


def optional_text(data, field, maximum=500):
    value = data.get(field, "")
    if not isinstance(value, str):
        raise HttpError(400, "Invalid text value.")
    value = value.strip()
    if len(value) > maximum:
        raise HttpError(400, "Text value is too long.")
    return value


def valid_email(value):
    value = value.strip().lower()
    if len(value) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
        raise HttpError(400, "Enter a valid email address.")
    return value


def parse_date(value, field_name):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise HttpError(400, field_name + " must be a valid date.")


def facility_patient(conn, facility_id, patient_id):
    row = conn.execute(
        "SELECT id FROM patients WHERE facility_id=%s AND id=%s",
        (facility_id, patient_id),
    ).fetchone()
    if not row:
        raise HttpError(404, "Patient record not found.")
    return row


def audit_hash(prev_hash, facility_id, seq, event_id, actor_id, action, entity, entity_id, request_id, occurred_at, metadata_json):
    material = "|".join([prev_hash, str(facility_id), str(seq), str(event_id), str(actor_id or ""), action, entity,
                         str(entity_id), request_id, occurred_at.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%S.%fZ"), metadata_json])
    return hashlib.sha256(material.encode()).hexdigest()


def canonical_json(value):
    return json.dumps(value or {}, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def audit(conn, auth, environ, action, entity, entity_id="", metadata=None):
    """Append an audit event to the facility's hash chain. Audit rows cannot be updated or deleted (migration 008)."""
    ip = client_ip(environ)
    facility_id = auth["facility_id"]
    conn.execute("SELECT pg_advisory_xact_lock(hashtext('audit:' || %s))", (str(facility_id),))
    last = conn.execute(
        "SELECT chain_seq,row_hash FROM audit_logs WHERE facility_id=%s AND chain_seq IS NOT NULL ORDER BY chain_seq DESC LIMIT 1",
        (facility_id,)).fetchone()
    seq, prev = ((last["chain_seq"] + 1), last["row_hash"]) if last else (1, "")
    event_id = uuid.uuid4()
    occurred_at = conn.execute("SELECT clock_timestamp() AS t").fetchone()["t"].replace(microsecond=0)
    metadata_json = canonical_json(metadata)
    request_id = environ.get("afya.request_id", "")
    row_hash = audit_hash(prev, facility_id, seq, event_id, auth["user_id"], action, entity, entity_id, request_id, occurred_at, metadata_json)
    conn.execute(
        """INSERT INTO audit_logs
           (id,facility_id,actor_id,action,entity_type,entity_id,request_id,ip_address,metadata,occurred_at,chain_seq,prev_hash,row_hash)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s,%s,%s)""",
        (event_id, facility_id, auth["user_id"], action, entity, str(entity_id), request_id, ip, metadata_json,
         occurred_at, seq, prev, row_hash),
    )


def verify_audit_chain(conn, facility_id):
    """Recompute the facility's audit hash chain. Returns a summary and the first problem found, if any."""
    prev, expected_seq, checked, problem = "", 1, 0, None
    rows = conn.execute(
        """SELECT id,actor_id,action,entity_type,entity_id,request_id,metadata,occurred_at,chain_seq,prev_hash,row_hash
           FROM audit_logs WHERE facility_id=%s AND chain_seq IS NOT NULL ORDER BY chain_seq""", (facility_id,))
    for row in rows:
        if row["chain_seq"] != expected_seq:
            problem = {"seq": expected_seq, "issue": "Event number " + str(expected_seq) + " is missing."}
            break
        recomputed = audit_hash(prev, facility_id, row["chain_seq"], row["id"], row["actor_id"], row["action"], row["entity_type"],
                                row["entity_id"], row["request_id"], row["occurred_at"], canonical_json(row["metadata"]))
        if row["prev_hash"] != prev or not hmac.compare_digest(recomputed, row["row_hash"] or ""):
            problem = {"seq": row["chain_seq"], "issue": "Event number " + str(row["chain_seq"]) + " was changed after it was recorded.",
                       "occurredAt": row["occurred_at"].isoformat()}
            break
        prev, expected_seq, checked = row["row_hash"], expected_seq + 1, checked + 1
    legacy = conn.execute("SELECT count(*) AS n FROM audit_logs WHERE facility_id=%s AND chain_seq IS NULL", (facility_id,)).fetchone()["n"]
    return {"ok": problem is None, "checked": checked, "legacyUnchained": legacy, "problem": problem,
            "lastHash": prev[:16]}


def map_patient(row, full, sha=None):
    result = {
        "id": str(row["id"]), "patient_number": row["patient_number"],
        "name": row["first_name"] + " " + row["last_name"],
        "sex": row["sex"], "phone": row["phone"], "email": row["email"],
        "created": row["created_at"].date().isoformat(),
    }
    if (full if sha is None else sha) and "sha_member_number" in row:
        result.update({"sha_member_number": row["sha_member_number"], "sha_eligibility": row["sha_eligibility"]})
    if full:
        result.update({
            "dob": row["date_of_birth"].isoformat() if row["date_of_birth"] else "",
            "blood": row["blood_group"], "allergies": row["allergies"],
            "next_of_kin": row["next_of_kin"], "consent_status": row["consent_status"],
            "communication_consent": bool(row.get("communication_consent", False)),
        })
    return result


def map_appointment(row):
    local = row["scheduled_at"].astimezone(TZ)
    return {
        "id": str(row["id"]), "patientId": str(row["patient_id"]),
        "date": local.date().isoformat(), "time": local.strftime("%H:%M"),
        "clinician": row["clinician"], "type": row["visit_type"],
        "status": row["status"], "note": row["note"],
        "reminder_requested": bool(row.get("reminder_requested", False)),
        "checked_in_at": row["checked_in_at"].isoformat() if row.get("checked_in_at") else "",
        "triage_level": row.get("triage_level") or "", "queue_number": row.get("queue_number"),
        "queue_date": row["queue_date"].isoformat() if row.get("queue_date") else "",
        "room": row.get("room") or "", "called_at": row["called_at"].isoformat() if row.get("called_at") else "",
    }


VITAL_FIELDS = {
    # field: (label, minimum, maximum, decimals allowed)
    "bp_systolic": ("Systolic blood pressure", 40, 300, False),
    "bp_diastolic": ("Diastolic blood pressure", 20, 200, False),
    "pulse": ("Pulse", 20, 250, False),
    "temperature_c": ("Temperature", 25, 45, True),
    "spo2": ("Oxygen saturation", 50, 100, False),
    "resp_rate": ("Respiratory rate", 4, 80, False),
    "weight_kg": ("Weight", 0.3, 400, True),
}
VITAL_COLUMNS = ",".join(VITAL_FIELDS)


def parse_vitals(data):
    values = {}
    for key, (label, low, high, decimals) in VITAL_FIELDS.items():
        raw = data.get(key)
        if raw in (None, ""):
            values[key] = None
            continue
        try:
            number = float(raw)
        except (TypeError, ValueError):
            raise HttpError(400, label + " must be a number.")
        if not decimals and number != int(number):
            raise HttpError(400, label + " must be a whole number.")
        if number < low or number > high:
            raise HttpError(400, label + " must be between " + str(low) + " and " + str(high) + ".")
        values[key] = round(number, 1) if decimals else int(number)
    if (values["bp_systolic"] is None) != (values["bp_diastolic"] is None):
        raise HttpError(400, "Enter both systolic and diastolic blood pressure.")
    return values


def vitals_summary(v):
    parts = []
    if v["bp_systolic"] is not None: parts.append("BP " + str(v["bp_systolic"]) + "/" + str(v["bp_diastolic"]))
    if v["pulse"] is not None: parts.append("Pulse " + str(v["pulse"]))
    if v["temperature_c"] is not None: parts.append("Temp " + str(v["temperature_c"]) + " °C")
    if v["spo2"] is not None: parts.append("SpO₂ " + str(v["spo2"]) + "%")
    if v["resp_rate"] is not None: parts.append("RR " + str(v["resp_rate"]))
    if v["weight_kg"] is not None: parts.append(str(v["weight_kg"]) + " kg")
    return " · ".join(parts)


def map_encounter(row):
    return {
        "id": str(row["id"]), "patientId": str(row["patient_id"]),
        "date": row["encounter_at"].astimezone(TZ).date().isoformat(),
        "clinician": row["clinician"], "diagnosis": row["diagnosis"],
        "notes": row["notes"], "vitals": row["vitals"], "follow_up": row["follow_up"],
        "subjective": row.get("subjective", ""), "objective": row.get("objective", ""),
        "assessment": row.get("assessment", ""), "plan": row.get("plan", ""),
        "vitals_data": {key: (float(row[key]) if row.get(key) is not None else None) for key in VITAL_FIELDS},
    }


def map_invoice(row):
    return {
        "id": str(row["id"]), "patientId": str(row["patient_id"]),
        "date": row["created_at"].astimezone(TZ).date().isoformat(),
        "description": row["description"], "amount": int(row["amount_kes"]),
        "status": row["status"], "method": row["method"] or "—",
        "amountPaid": int(row.get("amount_paid_kes") or 0),
        "balance": max(0, int(row["amount_kes"]) - int(row.get("amount_paid_kes") or 0)) if row["status"] == "Pending" else 0,
    }


def map_medicine(row):
    return {
        "id": str(row["id"]), "name": row["name"], "category": row["category"],
        "stock": row["stock"], "reorder": row["reorder_level"], "unit": row["unit"],
        "expiry": row["expiry"].isoformat() if row["expiry"] else "",
    }


def map_prescription(row):
    return {
        "id": str(row["id"]), "patientId": str(row["patient_id"]),
        "medicineId": str(row["medicine_id"]), "medicine": row["medicine_name"],
        "quantity": row["quantity"], "dosage": row["dosage"],
        "frequency": row["frequency"], "duration": row["duration"],
        "prescriber": row["prescriber"], "status": row["status"],
        "created": row["created_at"].astimezone(TZ).date().isoformat(),
        "safetyWarning": row.get("safety_warning", "") or "", "safetyReviewed": bool(row.get("safety_reviewed_at")),
    }


def map_lab(row):
    return {
        "id": str(row["id"]), "patientId": str(row["patient_id"]),
        "test": row["test_name"], "requested": row["requested_at"].astimezone(TZ).date().isoformat(),
        "priority": row["priority"], "status": row["status"], "result": row["result"],
        "validated_at": row["validated_at"].isoformat() if row.get("validated_at") else "",
        "reviewed_at": row["reviewed_at"].isoformat() if row.get("reviewed_at") else "",
        "reviewed": bool(row.get("reviewed_at")), "reviewNote": row.get("review_note", "") or "",
    }


def map_user(row):
    return {
        "id": str(row["id"]), "name": row["full_name"],
        "role": ROLE_LABELS[row["role"]], "role_key": row["role"],
        "department": row["department"], "email": row["email"],
        "status": "Active" if row["is_active"] else "Inactive",
        "mfa": bool(row.get("totp_enabled_at")),
    }


def map_care_enrollment(row):
    return {"id":str(row["id"]),"patientId":str(row["patient_id"]),"patientNumber":row["patient_number"],
            "patientName":(row["first_name"]+" "+row["last_name"]).strip(),"program":row["program_key"],
            "label":row["label"],"due":row["next_due"].isoformat(),"status":row["status"],"notes":row["notes"]}


def map_referral(row):
    return {"id":str(row["id"]),"patientId":str(row["patient_id"]),"patientNumber":row["patient_number"],
            "patientName":(row["first_name"]+" "+row["last_name"]).strip(),"destination":row["destination"],
            "destinationFacilityId":str(row["destination_facility_id"]) if row.get("destination_facility_id") else "",
            "reason":row["reason"],"priority":row["priority"],"status":row["status"],
            "created":row["created_at"].astimezone(TZ).date().isoformat()}


def continuity_mesh(conn, auth):
    rows=conn.execute("""SELECT h.id,h.origin_facility_id,h.destination_facility_id,h.status,h.summary,h.created_at,
           src.name AS source_name,dst.name AS destination_name,r.reason,r.priority,p.first_name,p.last_name,p.patient_number
           FROM care_handoffs h JOIN facilities src ON src.id=h.origin_facility_id
           JOIN facilities dst ON dst.id=h.destination_facility_id
           JOIN referrals r ON r.facility_id=h.origin_facility_id AND r.id=h.referral_id
           JOIN patients p ON p.facility_id=h.origin_facility_id AND p.id=h.patient_id
           WHERE h.origin_facility_id=%s OR h.destination_facility_id=%s
           ORDER BY h.created_at DESC LIMIT 200""",(auth["facility_id"],auth["facility_id"])).fetchall()
    items=[]
    for row in rows:
        inbound=row["destination_facility_id"]==auth["facility_id"]
        patient_name=(row["first_name"]+" "+row["last_name"]).strip()
        if inbound:
            for entry in row["summary"].get("entry",[]):
                resource=entry.get("resource",{})
                if resource.get("resourceType")=="Patient":
                    name=resource.get("name",[{}])[0]
                    patient_name=" ".join([*name.get("given",[]),name.get("family","")]).strip() or "Referred patient"
                    break
        items.append({"id":str(row["id"]),"inbound":inbound,"patientName":patient_name,
            "patientNumber":row["patient_number"] if not inbound else "Shared summary",
            "source":row["source_name"],"destination":row["destination_name"],"reason":row["reason"],
            "priority":row["priority"],"status":row["status"],"created":row["created_at"].astimezone(TZ).isoformat(),
            "summary":row["summary"] if inbound else None})
    return items


def map_patient_message(row):
    return {"id":str(row["id"]),"patientId":str(row["patient_id"]),"patientName":(row["first_name"]+" "+row["last_name"]).strip(),
            "channel":row["channel"],"destination":row["destination"],"message":row["message"],
            "status":row["status"],"scheduled":row["scheduled_at"].astimezone(TZ).isoformat()}


def dataset_page(conn, auth, name, offset=0, limit=100):
    facility_id, role = auth["facility_id"], auth["role"]
    specs = {
        "patients": ("patients.read",
            """SELECT id,patient_number,first_name,last_name,sex,date_of_birth,phone,email,blood_group,allergies,next_of_kin,consent_status,communication_consent,sha_member_number,sha_eligibility,created_at
               FROM patients WHERE facility_id=%s ORDER BY created_at DESC""",
            "patients", lambda r: map_patient(r, role in ACCESS["patients.full"], role in SHA_VIEW_ROLES)),
        "appointments": ("appointments.read",
            """SELECT id,patient_id,scheduled_at,clinician,visit_type,status,note,reminder_requested,checked_in_at,triage_level,queue_number,queue_date,room,called_at
               FROM appointments WHERE facility_id=%s ORDER BY scheduled_at DESC""",
            "appointments", map_appointment),
        "visits": ("clinical.read",
            """SELECT id,patient_id,encounter_at,clinician,diagnosis,notes,vitals,follow_up,subjective,objective,assessment,plan,""" + VITAL_COLUMNS + """
               FROM encounters WHERE facility_id=%s ORDER BY encounter_at DESC""",
            "encounters", map_encounter),
        "invoices": ("billing.read",
            """SELECT id,patient_id,created_at,description,amount_kes,status,method,amount_paid_kes
               FROM invoices WHERE facility_id=%s ORDER BY created_at DESC""",
            "invoices", map_invoice),
        "medicines": ("pharmacy.read",
            """SELECT id,name,category,stock,reorder_level,unit,expiry
               FROM medicines WHERE facility_id=%s ORDER BY name""",
            "medicines", map_medicine),
        "prescriptions": ("prescriptions.read",
            """SELECT p.id,p.patient_id,p.medicine_id,m.name AS medicine_name,p.quantity,p.dosage,p.frequency,p.duration,p.prescriber,p.status,p.created_at,p.safety_warning,p.safety_reviewed_at
               FROM prescriptions p JOIN medicines m ON m.id=p.medicine_id AND m.facility_id=p.facility_id
               WHERE p.facility_id=%s ORDER BY p.created_at DESC""",
            "prescriptions", map_prescription),
        "labs": ("labs.read",
            """SELECT id,patient_id,test_name,priority,status,result,requested_at,validated_at,reviewed_at,review_note
               FROM lab_requests WHERE facility_id=%s ORDER BY requested_at DESC""",
            "lab_requests", map_lab),
        "staff": ("staff.read",
            """SELECT id,full_name,role,department,email,is_active,totp_enabled_at
               FROM users WHERE facility_id=%s ORDER BY full_name""",
            "users", map_user),
        "care": ("continuity.read",
            """SELECT c.id,c.patient_id,p.patient_number,p.first_name,p.last_name,c.program_key,c.label,c.next_due,c.status,c.notes
               FROM care_enrollments c JOIN patients p ON p.id=c.patient_id AND p.facility_id=c.facility_id
               WHERE c.facility_id=%s ORDER BY c.next_due""",
            "care_enrollments", map_care_enrollment),
        "referrals": ("referrals.read",
            """SELECT r.id,r.patient_id,r.destination_facility_id,p.patient_number,p.first_name,p.last_name,COALESCE(dest.name,r.destination) AS destination,r.reason,r.priority,r.status,r.created_at
               FROM referrals r JOIN patients p ON p.id=r.patient_id AND p.facility_id=r.facility_id
               LEFT JOIN facilities dest ON dest.id=r.destination_facility_id
               WHERE r.facility_id=%s ORDER BY r.created_at DESC""",
            "referrals", map_referral),
        "communications": ("communications.read",
            """SELECT m.id,m.patient_id,p.first_name,p.last_name,m.channel,m.destination,m.message,m.status,m.scheduled_at
               FROM patient_messages m JOIN patients p ON p.id=m.patient_id AND p.facility_id=m.facility_id
               WHERE m.facility_id=%s ORDER BY m.created_at DESC""",
            "patient_messages", map_patient_message),
        "claims": ("claims.read",
            """SELECT c.*,p.first_name,p.last_name,p.patient_number
               FROM sha_claims c JOIN patients p ON p.id=c.patient_id AND p.facility_id=c.facility_id
               WHERE c.facility_id=%s ORDER BY c.created_at DESC""",
            "sha_claims", map_claim),
        "batches": ("pharmacy.read",
            """SELECT b.id,b.medicine_id,m.name AS medicine_name,m.unit,b.batch_number,b.expiry,b.quantity,b.unit_cost_kes,b.received_at
               FROM medicine_batches b JOIN medicines m ON m.id=b.medicine_id AND m.facility_id=b.facility_id
               WHERE b.facility_id=%s AND b.quantity>0 ORDER BY b.expiry NULLS LAST, m.name""",
            "medicine_batches", map_batch),
        "sms": ("communications.read",
            """SELECT s.id,s.patient_id,p.first_name,p.last_name,s.template,s.destination,s.body,s.provider,s.status,s.error,s.created_at
               FROM sms_outbox s JOIN patients p ON p.id=s.patient_id AND p.facility_id=s.facility_id
               WHERE s.facility_id=%s ORDER BY s.created_at DESC""",
            "sms_outbox", map_sms),
        "payments": ("billing.read",
            """SELECT * FROM mpesa_payments WHERE facility_id=%s ORDER BY created_at DESC""",
            "mpesa_payments", map_mpesa),
    }
    if name == "waitlist":
        specs[name] = ("appointments.waitlist",
            """SELECT id,patient_id,preferred_date,visit_type,note,status,created_at FROM appointment_waitlist WHERE facility_id=%s ORDER BY created_at DESC""",
            "appointment_waitlist", lambda r: {"id":str(r["id"]),"patientId":str(r["patient_id"]),"preferred_date":r["preferred_date"].isoformat() if r["preferred_date"] else "","type":r["visit_type"],"note":r["note"],"status":r["status"],"created":r["created_at"].astimezone(TZ).date().isoformat()})
    if name not in specs:
        raise HttpError(404, "Dataset not found.")
    permission, select_sql, table_name, mapper = specs[name]
    if name == "medicines" and role in ACCESS["prescriptions.create"]:
        require_auth(auth)
    else:
        require_permission(auth, permission)
    count = conn.execute("SELECT count(*) AS n FROM " + table_name + " WHERE facility_id=%s" + (" AND quantity>0" if name == "batches" else ""), (facility_id,)).fetchone()["n"]
    rows = conn.execute(select_sql + " LIMIT %s OFFSET %s", (facility_id, limit, offset)).fetchall()
    return {"items": [mapper(row) for row in rows], "total": count, "offset": offset, "next_offset": offset + limit if offset + limit < count else None}


def bootstrap(conn, auth):
    facility_id, role = auth["facility_id"], auth["role"]
    routes = ROUTES[role]
    result = {
        "user": {
            "id": str(auth["user_id"]), "name": auth["full_name"], "email": auth["email"],
            "role": ROLE_LABELS[role], "role_key": role,
            "mfa_enabled": bool(auth.get("totp_enabled_at")),
        },
        "facility": {"id": str(facility_id), "code": auth["facility_code"], "name": auth["facility_name"],
                     "mfaRequired": bool(auth.get("mfa_required"))},
        "demoContentEnabled": os.environ.get("AFYA_DEMO_CONTENT", "false").lower() == "true",
        "integrations": integration_status(facility_cfg(conn, auth)),
        "permissions": {
            "routes": routes,
            "actions": [name for name, roles in ACCESS.items() if role in roles],
        },
    }
    totals = {}
    datasets = []
    if "patients" in routes: datasets.append(("patients","patients"))
    if "appointments" in routes:
        datasets.append(("appointments","appointments"))
        if role in ACCESS["appointments.waitlist"]: datasets.append(("waitlist","waitlist"))
    if "clinical" in routes: datasets.append(("visits","visits"))
    if "billing" in routes: datasets.append(("invoices","invoices"))
    if "pharmacy" in routes or role in ACCESS["prescriptions.create"]: datasets.append(("medicines","medicines"))
    if role in ACCESS["prescriptions.read"]: datasets.append(("prescriptions","prescriptions"))
    if "laboratory" in routes: datasets.append(("labs","labs"))
    if "staff" in routes: datasets.append(("staff","staff"))
    if "continuity" in routes: datasets.append(("care","care"))
    if "referrals" in routes: datasets.append(("referrals","referrals"))
    if "communications" in routes:
        datasets.append(("communications","communications"))
        datasets.append(("sms","sms"))
    if role in ACCESS["claims.read"]: datasets.append(("claims","claims"))
    if role in ACCESS["pharmacy.read"]: datasets.append(("batches","batches"))
    if role in ACCESS["billing.read"]: datasets.append(("payments","payments"))
    for key, dataset in datasets:
        page = dataset_page(conn,auth,dataset,0,100)
        result[key] = page["items"]
        totals[key] = page["total"]
    result["totals"] = totals
    result["activity"] = activity(conn, auth)
    result.setdefault("patients", [])
    result.setdefault("appointments", [])
    result.setdefault("waitlist", [])
    result.setdefault("visits", [])
    result.setdefault("invoices", [])
    result.setdefault("medicines", [])
    result.setdefault("prescriptions", [])
    result.setdefault("labs", [])
    result.setdefault("staff", [])
    result.setdefault("care", [])
    result.setdefault("referrals", [])
    result.setdefault("communications", [])
    result.setdefault("mesh", [])
    result.setdefault("facilityDirectory", [])
    for key in ("claims","batches","sms","payments"):
        result.setdefault(key, [])
    if role in ACCESS["queue.display.manage"]:
        result["queueDisplayConfigured"] = bool(conn.execute("SELECT queue_display_token_hash FROM facilities WHERE id=%s",(facility_id,)).fetchone()["queue_display_token_hash"])
    if "mesh" in routes:
        result["facilityDirectory"]=[{"id":str(r["id"]),"code":r["code"],"name":r["name"]} for r in conn.execute("SELECT id,code,name FROM facilities WHERE id<>%s ORDER BY name",(facility_id,)).fetchall()]
        result["mesh"] = continuity_mesh(conn,auth)
    return result


def activity(conn, auth):
    """Real daily counts for the last 7 days (facility time zone), limited to what the role may read."""
    facility_id, role = auth["facility_id"], auth["role"]
    today = now_local().date()
    days = [(today - timedelta(days=6 - i)) for i in range(7)]
    start = datetime.combine(days[0], time.min, TZ)
    result = {"days": [d.isoformat() for d in days]}
    def counts(sql):
        rows = conn.execute(sql, (TZ.key, facility_id, start)).fetchall()
        found = {r["day"]: r["n"] for r in rows}
        return [found.get(d, 0) for d in days]
    if role in ACCESS["clinical.read"]:
        result["encounters"] = counts("SELECT (encounter_at AT TIME ZONE %s)::date AS day,count(*) AS n FROM encounters WHERE facility_id=%s AND encounter_at>=%s GROUP BY 1")
    if role in ACCESS["appointments.read"]:
        result["appointments"] = counts("SELECT (scheduled_at AT TIME ZONE %s)::date AS day,count(*) AS n FROM appointments WHERE facility_id=%s AND scheduled_at>=%s AND status<>'Cancelled' GROUP BY 1")
    return result


def normalize_patient_id(conn, facility_id, raw):
    try:
        patient_id = uuid.UUID(raw)
    except (ValueError, TypeError, AttributeError):
        raise HttpError(400, "Invalid patient reference.")
    facility_patient(conn, facility_id, patient_id)
    return patient_id


NO_ALLERGY_TEXT = ("", "none", "nka", "no known allergies", "not recorded")


def latest_sharing_consent(conn, facility_id, patient_id, purpose):
    return conn.execute(
        """SELECT granted,expires_at FROM patient_sharing_consents
           WHERE facility_id=%s AND patient_id=%s AND purpose=%s
           ORDER BY recorded_at DESC LIMIT 1""",(facility_id,patient_id,purpose),
    ).fetchone()


def patient_passport(conn, facility_id, patient_id, facility_name):
    person=conn.execute(
        """SELECT id,patient_number,first_name,last_name,sex,date_of_birth,phone,email,blood_group,allergies
           FROM patients WHERE facility_id=%s AND id=%s""",(facility_id,patient_id),
    ).fetchone()
    if not person: raise HttpError(404,"Patient not found.")
    patient_ref="Patient/"+str(person["id"])
    patient={"resourceType":"Patient","id":str(person["id"]),"identifier":[{"system":"https://afycore.health/facility-patient-id","value":person["patient_number"]}],
        "name":[{"family":person["last_name"],"given":[person["first_name"]]}],"active":True,
        "gender":{"Female":"female","Male":"male"}.get(person["sex"],"unknown")}
    if person["date_of_birth"]: patient["birthDate"]=person["date_of_birth"].isoformat()
    telecom=[]
    if person["phone"]: telecom.append({"system":"phone","value":person["phone"]})
    if person["email"]: telecom.append({"system":"email","value":person["email"]})
    if telecom: patient["telecom"]=telecom
    entries=[{"resource":patient}]
    if person["allergies"].strip().lower() not in NO_ALLERGY_TEXT:
        entries.append({"resource":{"resourceType":"AllergyIntolerance","id":str(uuid.uuid5(person["id"],"allergy")),"patient":{"reference":patient_ref},"clinicalStatus":{"text":"Active - verify source record"},"verificationStatus":{"text":"Unconfirmed free-text record"},"code":{"text":person["allergies"]}}})
    encounters=conn.execute(
        """SELECT id,encounter_at,clinician,diagnosis
           FROM encounters WHERE facility_id=%s AND patient_id=%s ORDER BY encounter_at DESC LIMIT 50""",(facility_id,patient_id),
    ).fetchall()
    for row in encounters:
        resource={"resourceType":"Encounter","id":str(row["id"]),"status":"finished","subject":{"reference":patient_ref},
                  "period":{"start":row["encounter_at"].isoformat()},"serviceProvider":{"display":facility_name},
                  "participant":[{"individual":{"display":row["clinician"]}}],"reasonCode":[{"text":row["diagnosis"]}],
                  "text":{"status":"generated","div":"<div>Clinical note requires review in source record.</div>"}}
        entries.append({"resource":resource})
    meds=conn.execute(
        """SELECT p.id,m.name,p.status,p.dosage,p.frequency,p.duration,p.safety_warning
           FROM prescriptions p JOIN medicines m ON m.id=p.medicine_id AND m.facility_id=p.facility_id
           WHERE p.facility_id=%s AND p.patient_id=%s AND p.status<>'Cancelled' ORDER BY p.created_at DESC LIMIT 100""",(facility_id,patient_id),
    ).fetchall()
    for row in meds:
        status={"Ordered":"active","Dispensed":"completed"}.get(row["status"],"unknown")
        if row["safety_warning"]: status="on-hold"
        entries.append({"resource":{"resourceType":"MedicationRequest","id":str(row["id"]),"status":status,"intent":"order","subject":{"reference":patient_ref},"medicationCodeableConcept":{"text":row["name"]},"dosageInstruction":[{"text":"; ".join(x for x in (row["dosage"],row["frequency"],row["duration"]) if x)}]}})
    labs=conn.execute(
        """SELECT id,test_name,status,result,requested_at,validated_at FROM lab_requests
           WHERE facility_id=%s AND patient_id=%s AND status<>'Cancelled' ORDER BY requested_at DESC LIMIT 100""",(facility_id,patient_id),
    ).fetchall()
    for row in labs:
        observation={"resourceType":"Observation","id":str(row["id"]),"status":"final" if row["status"]=="Validated" else "preliminary",
            "subject":{"reference":patient_ref},"code":{"text":row["test_name"]},"effectiveDateTime":row["requested_at"].isoformat()}
        if row["result"]: observation["valueString"]=row["result"]
        if row["validated_at"]: observation["issued"]=row["validated_at"].isoformat()
        entries.append({"resource":observation})
    return {"resourceType":"Bundle","id":str(uuid.uuid4()),"type":"collection","timestamp":now_local().isoformat(),
            "total":len(entries),"entry":entries}


def consent_current(consent):
    return bool(consent and consent["granted"] and not (consent["expires_at"] and consent["expires_at"]<=now_local()))


# ---------------------------------------------------------------------------
# Kenya operations: M-Pesa, SHA claims, SMS, stock batches, queue, MOH, MCH
# ---------------------------------------------------------------------------

def env(name, default=""):
    return os.environ.get(name, default).strip()


# Integration settings: values a facility administrator saves in the app override the
# server environment. Secrets are encrypted with AES-GCM before they reach the database.
INTEGRATION_FIELDS = {
    "MPESA_ENV": ("mpesa", False), "MPESA_CONSUMER_KEY": ("mpesa", True), "MPESA_CONSUMER_SECRET": ("mpesa", True),
    "MPESA_SHORTCODE": ("mpesa", False), "MPESA_PASSKEY": ("mpesa", True), "MPESA_CALLBACK_URL": ("mpesa", False),
    "SMS_PROVIDER": ("sms", False), "AT_USERNAME": ("sms", False), "AT_API_KEY": ("sms", True), "AT_SENDER_ID": ("sms", False),
}
INTEGRATION_DEFAULTS = {"MPESA_ENV": "sandbox", "SMS_PROVIDER": "stub"}
SECRET_KEY_VERSION = "v1"


def secrets_cipher():
    """Return (key_id, AESGCM) or (None, None). AFYA_SECRETS_KEY wins; otherwise derive from AFYA_SECRET_KEY with HKDF."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF
        from cryptography.hazmat.primitives import hashes
    except ImportError:
        return None, None
    material, key_id = env("AFYA_SECRETS_KEY"), "ek"
    if not material:
        material, key_id = SECRET_KEY, "sk"
    if not material or len(material) < 32:
        return None, None
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"afyacore-integration-settings",
               info=b"integration-secrets-" + key_id.encode()).derive(material.encode())
    return key_id, AESGCM(key)


def encrypt_secret(facility_id, name, value):
    key_id, aead = secrets_cipher()
    if not aead:
        raise HttpError(409, "Secrets cannot be saved until AFYA_SECRETS_KEY (or a 32+ character AFYA_SECRET_KEY) is set on the server.")
    nonce = secrets.token_bytes(12)
    sealed = aead.encrypt(nonce, value.encode(), (str(facility_id) + "|" + name).encode())
    return SECRET_KEY_VERSION + ":" + key_id + ":" + base64.urlsafe_b64encode(nonce + sealed).decode()


def decrypt_secret(facility_id, name, stored):
    try:
        version, key_id, blob = stored.split(":", 2)
        current_id, aead = secrets_cipher()
        if version != SECRET_KEY_VERSION or not aead or key_id != current_id:
            return None
        raw = base64.urlsafe_b64decode(blob.encode())
        return aead.decrypt(raw[:12], raw[12:], (str(facility_id) + "|" + name).encode()).decode()
    except Exception:
        return None


def integration_config(conn=None, facility_id=None):
    """Effective settings for a facility: {"values": {...}, "sources": {...}, "unreadable": [...], "saved": {...}}."""
    values, sources, unreadable, saved = {}, {}, [], {}
    for name in INTEGRATION_FIELDS:
        value = env(name)
        values[name] = value
        sources[name] = "env" if value and value != INTEGRATION_DEFAULTS.get(name) else ("default" if name in INTEGRATION_DEFAULTS else "")
        if not value and name in INTEGRATION_DEFAULTS:
            values[name] = INTEGRATION_DEFAULTS[name]
    if conn is not None and facility_id is not None:
        rows = conn.execute("SELECT setting_key,setting_value,is_secret,hint,updated_at FROM integration_settings WHERE facility_id=%s", (facility_id,)).fetchall()
        for row in rows:
            name = row["setting_key"]
            value = decrypt_secret(facility_id, name, row["setting_value"]) if row["is_secret"] else row["setting_value"]
            saved[name] = {"hint": row["hint"], "updatedAt": row["updated_at"].isoformat() if row["updated_at"] else None}
            if value is None:
                unreadable.append(name)
                continue
            values[name] = value
            sources[name] = "app"
    return {"values": values, "sources": sources, "unreadable": unreadable, "saved": saved}


def mpesa_mode(cfg=None):
    v = (cfg or integration_config())["values"]
    keys = ("MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_SHORTCODE", "MPESA_PASSKEY", "MPESA_CALLBACK_URL")
    if not all(v.get(k) for k in keys):
        return "stub"
    return "production" if v.get("MPESA_ENV", "sandbox").lower() == "production" else "sandbox"


def sms_provider(cfg=None):
    v = (cfg or integration_config())["values"]
    if v.get("SMS_PROVIDER", "stub").lower() == "africastalking" and v.get("AT_USERNAME") and v.get("AT_API_KEY"):
        return "africastalking"
    return "stub"


def integration_status(cfg=None):
    cfg = cfg or integration_config()
    return {"mpesa": mpesa_mode(cfg), "sms": sms_provider(cfg), "shaEligibility": "manual"}


def facility_cfg(conn, auth):
    return integration_config(conn, auth["facility_id"])


def integration_settings_view(conn, facility_id):
    cfg = integration_config(conn, facility_id)
    key_id, aead = secrets_cipher()
    fields = {}
    for name, (section, secret) in INTEGRATION_FIELDS.items():
        value, source = cfg["values"].get(name, ""), cfg["sources"].get(name, "")
        entry = {"section": section, "secret": secret, "source": source, "set": bool(value) and source != "default",
                 "unreadable": name in cfg["unreadable"]}
        if secret:
            entry["hint"] = cfg["saved"].get(name, {}).get("hint", "") if source == "app" else (value[-4:] if len(value) >= 8 else "")
        else:
            entry["value"] = value
        if name in cfg["saved"]:
            entry["updatedAt"] = cfg["saved"][name]["updatedAt"]
        fields[name] = entry
    return {"fields": fields, "status": integration_status(cfg), "encryptionReady": bool(aead),
            "keySource": {"ek": "AFYA_SECRETS_KEY", "sk": "derived from AFYA_SECRET_KEY"}.get(key_id, "")}


def validate_integration_value(name, value):
    if name == "MPESA_ENV" and value not in ("sandbox", "production"):
        raise HttpError(400, "Choose sandbox or production for the M-Pesa environment.")
    if name == "SMS_PROVIDER" and value not in ("stub", "africastalking"):
        raise HttpError(400, "Choose test mode or Africa's Talking for SMS.")
    if name == "MPESA_SHORTCODE" and not re.fullmatch(r"\d{5,7}", value):
        raise HttpError(400, "The M-Pesa shortcode is 5 to 7 digits.")
    if name == "MPESA_CALLBACK_URL":
        parts = urllib.parse.urlsplit(value)
        if parts.scheme != "https" or not parts.netloc or parts.query or parts.fragment:
            raise HttpError(400, "The callback URL must be a public https:// address, for example https://health.example.com/api/mpesa/callback.")
        if parts.hostname in ("localhost", "127.0.0.1") or (parts.hostname or "").endswith(".local"):
            raise HttpError(400, "Safaricom cannot reach a local address. Use your public https domain.")
    if name == "AT_USERNAME" and not re.fullmatch(r"[A-Za-z0-9_.\-]{2,64}", value):
        raise HttpError(400, "Enter the Africa's Talking username (use sandbox for the sandbox).")
    if name == "AT_SENDER_ID" and not re.fullmatch(r"[A-Za-z0-9 ]{1,11}", value):
        raise HttpError(400, "A sender ID is up to 11 letters or numbers.")
    if name in ("MPESA_CONSUMER_KEY", "MPESA_CONSUMER_SECRET", "MPESA_PASSKEY", "AT_API_KEY"):
        if not 8 <= len(value) <= 512 or re.search(r"\s", value):
            raise HttpError(400, "That key does not look right. Paste it again without spaces.")


def http_probe(url, headers):
    """GET an external API for a connection test. Returns (ok, http_status, json_or_None). Never logs secrets."""
    request = urllib.request.Request(url, headers={**headers, "Accept": "application/json"}, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=15) as response:
            return True, response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        return False, exc.code, None
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        LOG.warning("Connection test to %s failed: %s", urllib.parse.urlsplit(url).netloc, type(exc).__name__)
        return False, 0, None


def normalize_msisdn(raw):
    value = re.sub(r"[\s\-()]", "", str(raw or ""))
    if value.startswith("+"):
        value = value[1:]
    if re.fullmatch(r"0[17]\d{8}", value):
        value = "254" + value[1:]
    if not re.fullmatch(r"254[17]\d{8}", value):
        raise HttpError(400, "Enter the phone number in the format 2547XXXXXXXX.")
    return value


def http_json(url, payload=None, headers=None, form=None, timeout=20):
    """Call an external HTTPS API. Errors are logged without request bodies or credentials."""
    data = None
    hdrs = dict(headers or {})
    if payload is not None:
        data = json.dumps(payload).encode()
        hdrs["Content-Type"] = "application/json"
    elif form is not None:
        data = urllib.parse.urlencode(form).encode()
        hdrs["Content-Type"] = "application/x-www-form-urlencoded"
    hdrs.setdefault("Accept", "application/json")
    request = urllib.request.Request(url, data=data, headers=hdrs, method="POST" if data is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        LOG.warning("External API %s returned HTTP %s", urllib.parse.urlsplit(url).netloc, exc.code)
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        LOG.warning("External API %s unreachable: %s", urllib.parse.urlsplit(url).netloc, type(exc).__name__)
    return None


def mpesa_callback_token():
    return hmac.new(SECRET_KEY.encode(), b"mpesa-callback", hashlib.sha256).hexdigest()[:40]


def mpesa_stk_push(mode, phone, amount, account_ref, description, cfg=None):
    v = (cfg or integration_config())["values"]
    base = "https://api.safaricom.co.ke" if mode == "production" else "https://sandbox.safaricom.co.ke"
    basic = base64.b64encode((v["MPESA_CONSUMER_KEY"] + ":" + v["MPESA_CONSUMER_SECRET"]).encode()).decode()
    token = http_json(base + "/oauth/v1/generate?grant_type=client_credentials", headers={"Authorization": "Basic " + basic})
    if not token or not token.get("access_token"):
        raise HttpError(502, "M-Pesa could not be reached. Try again, or record the payment manually.")
    shortcode = v["MPESA_SHORTCODE"]
    stamp = now_local().strftime("%Y%m%d%H%M%S")
    password = base64.b64encode((shortcode + v["MPESA_PASSKEY"] + stamp).encode()).decode()
    callback = v["MPESA_CALLBACK_URL"].rstrip("/") + "/" + mpesa_callback_token()
    result = http_json(base + "/mpesa/stkpush/v1/processrequest", payload={
        "BusinessShortCode": shortcode, "Password": password, "Timestamp": stamp,
        "TransactionType": "CustomerPayBillOnline", "Amount": int(amount), "PartyA": phone,
        "PartyB": shortcode, "PhoneNumber": phone, "CallBackURL": callback,
        "AccountReference": account_ref[:12], "TransactionDesc": description[:13],
    }, headers={"Authorization": "Bearer " + token["access_token"]})
    if not result or str(result.get("ResponseCode")) != "0" or not result.get("CheckoutRequestID"):
        raise HttpError(502, "M-Pesa did not accept the payment request. Check the phone number and try again.")
    return str(result.get("MerchantRequestID", "")), str(result["CheckoutRequestID"])


def parse_stk_callback(data):
    try:
        cb = data["Body"]["stkCallback"]
        checkout = cb["CheckoutRequestID"]
        code = int(cb["ResultCode"])
    except (KeyError, TypeError, ValueError):
        raise HttpError(400, "Invalid M-Pesa callback payload.")
    if not isinstance(checkout, str) or not 1 <= len(checkout) <= 100:
        raise HttpError(400, "Invalid M-Pesa callback payload.")
    items = {}
    meta = cb.get("CallbackMetadata") or {}
    for item in meta.get("Item", []) if isinstance(meta, dict) else []:
        if isinstance(item, dict) and "Name" in item:
            items[item["Name"]] = item.get("Value")
    return {"checkout": checkout, "code": code, "desc": str(cb.get("ResultDesc", ""))[:200],
            "receipt": str(items.get("MpesaReceiptNumber") or ""), "amount": items.get("Amount")}


def apply_mpesa_result(conn, result):
    """Idempotently apply an STK callback (real or simulated) to the payment and its invoice."""
    pay = conn.execute("SELECT * FROM mpesa_payments WHERE checkout_request_id=%s FOR UPDATE", (result["checkout"],)).fetchone()
    if not pay:
        return {"ok": False, "reason": "unknown_request"}
    if pay["status"] != "Pending":
        return {"ok": True, "duplicate": True, "status": pay["status"]}
    system = {"facility_id": pay["facility_id"], "user_id": None}
    environ = {"afya.request_id": "mpesa-callback"}
    if result["code"] != 0:
        status = "Cancelled" if result["code"] == 1032 else "Failed"
        conn.execute("UPDATE mpesa_payments SET status=%s,result_code=%s,result_desc=%s,completed_at=now() WHERE id=%s",
                     (status, result["code"], result["desc"], pay["id"]))
        audit(conn, system, environ, "mpesa_payment_" + status.lower(), "mpesa_payment", pay["id"], {"result_code": result["code"]})
        return {"ok": True, "status": status}
    receipt = result["receipt"].strip().upper()
    try:
        amount = int(float(result["amount"]))
    except (TypeError, ValueError):
        amount = 0
    if not re.fullmatch(r"[A-Z0-9]{8,14}", receipt) or amount < 1:
        conn.execute("UPDATE mpesa_payments SET status='Failed',result_code=%s,result_desc=%s,completed_at=now() WHERE id=%s",
                     (result["code"], "Callback missing receipt or amount", pay["id"]))
        return {"ok": True, "status": "Failed"}
    if conn.execute("SELECT 1 FROM mpesa_payments WHERE mpesa_receipt=%s", (receipt,)).fetchone():
        return {"ok": True, "duplicate": True, "status": "Paid"}
    conn.execute("""UPDATE mpesa_payments SET status='Paid',result_code=0,result_desc=%s,mpesa_receipt=%s,amount_paid_kes=%s,completed_at=now()
                    WHERE id=%s""", (result["desc"], receipt, amount, pay["id"]))
    invoice = conn.execute("SELECT id,amount_kes,amount_paid_kes,status FROM invoices WHERE facility_id=%s AND id=%s FOR UPDATE",
                           (pay["facility_id"], pay["invoice_id"])).fetchone()
    paid_total = int(invoice["amount_paid_kes"]) + amount
    if invoice["status"] == "Pending" and paid_total >= int(invoice["amount_kes"]):
        conn.execute("UPDATE invoices SET amount_paid_kes=%s,status='Paid',method='M-Pesa',paid_at=now() WHERE id=%s", (paid_total, invoice["id"]))
        invoice_status = "Paid"
    else:
        conn.execute("UPDATE invoices SET amount_paid_kes=%s WHERE id=%s", (paid_total, invoice["id"]))
        invoice_status = "Part-paid" if invoice["status"] == "Pending" else invoice["status"]
    audit(conn, system, environ, "mpesa_payment_received", "invoice", invoice["id"],
          {"payment_id": str(pay["id"]), "amount_kes": amount, "receipt": receipt, "mode": pay["mode"]})
    return {"ok": True, "status": "Paid", "invoiceStatus": invoice_status}


def map_mpesa(row):
    return {"id": str(row["id"]), "invoiceId": str(row["invoice_id"]), "phone": row["phone"][:6] + "***" + row["phone"][-3:],
            "amount": int(row["amount_kes"]), "mode": row["mode"], "status": row["status"], "receipt": row["mpesa_receipt"],
            "paid": int(row["amount_paid_kes"] or 0), "resultDesc": row["result_desc"],
            "created": row["created_at"].astimezone(TZ).isoformat()}


SHA_ELIGIBILITY = ("Not checked", "Pending manual check", "Eligible", "Not eligible")


def sha_eligibility_check(member_number):
    """Pluggable eligibility check. No SHA API credentials are configured, so staff verify manually."""
    return "Pending manual check" if member_number else "Not checked"


ICD10_PATTERN = re.compile(r"[A-Z][0-9][0-9A-Z](\.[0-9A-Z]{1,4})?")


def map_claim(row):
    return {"id": str(row["id"]), "claimNumber": row["claim_number"], "patientId": str(row["patient_id"]),
            "patientName": (row["first_name"] + " " + row["last_name"]).strip(), "patientNumber": row["patient_number"],
            "encounterId": str(row["encounter_id"]) if row["encounter_id"] else "", "memberNumber": row["member_number"],
            "diagnosis": row["diagnosis"], "icd10": row["icd10_code"], "services": row["services"],
            "amount": int(row["amount_claimed_kes"]), "status": row["status"], "rejectionReason": row["rejection_reason"],
            "paidAmount": int(row["amount_paid_kes"]) if row["amount_paid_kes"] is not None else None,
            "created": row["created_at"].astimezone(TZ).date().isoformat(),
            "submitted": row["submitted_at"].astimezone(TZ).date().isoformat() if row["submitted_at"] else ""}


SMS_TEMPLATES = {
    "appointment_reminder": ("Appointment reminder", "Hello {first_name}, this is a reminder of your appointment at {facility} on {date} at {time}. Please call the facility if you need to reschedule."),
    "missed_visit": ("Missed-visit recall", "Hello {first_name}, we missed you at {facility} on {date}. Please contact us to book a new visit."),
    "immunisation_due": ("Immunisation due", "Hello, {first_name}'s next routine immunisation is due on {date} at {facility}. Please bring the child health booklet."),
    "results_ready": ("Results ready", "Hello {first_name}, your test results are ready at {facility}. Please visit or call us to discuss them with your clinician."),
    "followup_due": ("Follow-up due", "Hello {first_name}, you have a follow-up visit due on {date} at {facility}. Please call us if you need another time."),
}


def friendly_date(value):
    return value.strftime("%d %b %Y").lstrip("0") if value else ""


def render_sms(template, first_name, facility, when=None, at_time=""):
    if template not in SMS_TEMPLATES:
        raise HttpError(400, "Select a valid message template.")
    first = re.sub(r"^DEMO\s*·\s*", "", first_name or "").strip() or "there"
    return SMS_TEMPLATES[template][1].format(first_name=first, facility=facility, date=friendly_date(when), time=at_time)


def sms_text_is_clinical(conn, facility_id, patient_id, text):
    lowered = " " + re.sub(r"\s+", " ", text.lower()) + " "
    rows = conn.execute("""SELECT diagnosis AS t FROM encounters WHERE facility_id=%s AND patient_id=%s
                           UNION SELECT result FROM lab_requests WHERE facility_id=%s AND patient_id=%s AND result<>''""",
                        (facility_id, patient_id, facility_id, patient_id)).fetchall()
    for row in rows:
        snippet = re.sub(r"\s+", " ", (row["t"] or "").strip().lower())
        if len(snippet) >= 4 and snippet in lowered:
            return True
    return False


def africastalking_send(to, message, cfg=None):
    v = (cfg or integration_config())["values"]
    username = v["AT_USERNAME"]
    host = "https://api.sandbox.africastalking.com" if username == "sandbox" else "https://api.africastalking.com"
    form = {"username": username, "to": "+" + to, "message": message}
    if v.get("AT_SENDER_ID"):
        form["from"] = v["AT_SENDER_ID"]
    result = http_json(host + "/version1/messaging", form=form, headers={"apiKey": v["AT_API_KEY"]})
    try:
        recipient = result["SMSMessageData"]["Recipients"][0]
        if recipient.get("status") == "Success":
            return "Sent", str(recipient.get("messageId", "")), ""
        return "Failed", "", str(recipient.get("status", "Rejected"))[:120]
    except (TypeError, KeyError, IndexError):
        return "Failed", "", "Provider did not accept the message"


def deliver_sms(conn, auth, environ, patient_id, template, body, dedupe_key=None, message_id=None):
    facility_id = auth["facility_id"]
    person = conn.execute("SELECT phone,communication_consent FROM patients WHERE facility_id=%s AND id=%s", (facility_id, patient_id)).fetchone()
    if not person:
        raise HttpError(404, "Patient record not found.")
    if not person["communication_consent"]:
        raise HttpError(403, "This patient has not consented to reminders.")
    to = normalize_msisdn(person["phone"])
    if dedupe_key and conn.execute("SELECT 1 FROM sms_outbox WHERE facility_id=%s AND dedupe_key=%s", (facility_id, dedupe_key)).fetchone():
        return {"skipped": True}
    cfg = facility_cfg(conn, auth)
    provider = sms_provider(cfg)
    if provider == "stub":
        status, reference, error = "Test-only", "test-mode", ""
    else:
        status, reference, error = africastalking_send(to, body, cfg)
    row = conn.execute("""INSERT INTO sms_outbox(facility_id,patient_id,message_id,template,destination,body,provider,status,provider_reference,error,dedupe_key,created_by)
                          VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                       (facility_id, patient_id, message_id, template, to, body, provider, status, reference, error, dedupe_key, auth.get("user_id"))).fetchone()
    if message_id:
        if status == "Sent":
            conn.execute("UPDATE patient_messages SET status='Sent',sent_at=now(),provider_reference=%s WHERE facility_id=%s AND id=%s", (reference, facility_id, message_id))
        elif status == "Failed":
            conn.execute("UPDATE patient_messages SET status='Failed',provider_reference=%s WHERE facility_id=%s AND id=%s", (error[:120], facility_id, message_id))
        else:
            conn.execute("UPDATE patient_messages SET provider_reference='test-mode' WHERE facility_id=%s AND id=%s", (facility_id, message_id))
    audit(conn, auth, environ, "sms_" + status.lower().replace("-", "_"), "sms_outbox", row["id"], {"template": template, "provider": provider})
    return {"id": str(row["id"]), "status": status, "provider": provider, "error": error}


def map_sms(row):
    return {"id": str(row["id"]), "patientId": str(row["patient_id"]), "patientName": (row["first_name"] + " " + row["last_name"]).strip(),
            "template": row["template"], "templateLabel": SMS_TEMPLATES.get(row["template"], ("Custom message",))[0],
            "destination": row["destination"][:6] + "***" + row["destination"][-3:], "body": row["body"], "provider": row["provider"],
            "status": row["status"], "error": row["error"], "created": row["created_at"].astimezone(TZ).isoformat()}


KEPI_SCHEDULE = [
    ("BCG", "BCG", 0), ("OPV0", "OPV birth dose", 0),
    ("OPV1", "OPV 1", 42), ("PENTA1", "Pentavalent 1", 42), ("PCV1", "PCV 1", 42), ("ROTA1", "Rotavirus 1", 42),
    ("OPV2", "OPV 2", 70), ("PENTA2", "Pentavalent 2", 70), ("PCV2", "PCV 2", 70), ("ROTA2", "Rotavirus 2", 70),
    ("OPV3", "OPV 3", 98), ("PENTA3", "Pentavalent 3", 98), ("PCV3", "PCV 3", 98), ("IPV", "IPV", 98),
    ("MR1", "Measles-Rubella 1", 274), ("MR2", "Measles-Rubella 2", 548),
]
KEPI_CODES = {code: label for code, label, _ in KEPI_SCHEDULE}
ANC_CONTACT_WEEKS = (12, 20, 26, 30, 34, 36, 38, 40)


def schedule_status(due, done, today):
    if done:
        return "Given"
    if due < today - timedelta(days=7):
        return "Overdue"
    if due <= today + timedelta(days=7):
        return "Due"
    return "Upcoming"


def kepi_schedule(dob, given, today=None):
    today = today or now_local().date()
    out = []
    for code, label, days in KEPI_SCHEDULE:
        due = dob + timedelta(days=days)
        record = given.get(code)
        out.append({"code": code, "label": label, "due": due.isoformat(),
                    "status": schedule_status(due, record is not None, today),
                    "givenOn": record["given_on"].isoformat() if record else "", "batch": record["batch"] if record else ""})
    return out


def anc_schedule(lmp, contacts, today=None):
    today = today or now_local().date()
    out = []
    for number, weeks in enumerate(ANC_CONTACT_WEEKS, 1):
        due = lmp + timedelta(weeks=weeks)
        done = contacts.get(number)
        status = "Done" if done else schedule_status(due, False, today)
        out.append({"contact": number, "weeks": weeks, "due": due.isoformat(), "status": status, "visitDate": done.isoformat() if done else ""})
    return out


def age_on(dob, day):
    if not dob:
        return None
    return day.year - dob.year - ((day.month, day.day) < (dob.month, dob.day))


def sync_medicine_stock(conn, facility_id, medicine_id):
    conn.execute("""UPDATE medicines SET
                      stock=(SELECT COALESCE(sum(quantity),0) FROM medicine_batches WHERE facility_id=%s AND medicine_id=%s),
                      expiry=(SELECT min(expiry) FROM medicine_batches WHERE facility_id=%s AND medicine_id=%s AND quantity>0)
                    WHERE facility_id=%s AND id=%s""",
                 (facility_id, medicine_id, facility_id, medicine_id, facility_id, medicine_id))


def receive_batch(conn, facility_id, medicine_id, batch_number, expiry, quantity, unit_cost, actor_id, reason):
    row = conn.execute("""INSERT INTO medicine_batches(facility_id,medicine_id,batch_number,expiry,quantity,unit_cost_kes,created_by)
                          VALUES(%s,%s,%s,%s,%s,%s,%s)
                          ON CONFLICT (facility_id,medicine_id,batch_number) DO UPDATE SET quantity=medicine_batches.quantity+EXCLUDED.quantity
                          RETURNING id""", (facility_id, medicine_id, batch_number, expiry, quantity, unit_cost, actor_id)).fetchone()
    conn.execute("INSERT INTO stock_movements(facility_id,medicine_id,quantity_delta,reason,created_by,batch_id) VALUES(%s,%s,%s,%s,%s,%s)",
                 (facility_id, medicine_id, quantity, reason, actor_id, row["id"]))
    sync_medicine_stock(conn, facility_id, medicine_id)
    return row["id"]


def fefo_take(conn, facility_id, medicine_id, quantity, reason, actor_id):
    """Remove stock first-expiring-first-out from in-date batches. Expired batches are never dispensed."""
    today = now_local().date()
    batches = conn.execute("""SELECT id,quantity,expiry FROM medicine_batches
                              WHERE facility_id=%s AND medicine_id=%s AND quantity>0 AND (expiry IS NULL OR expiry>=%s)
                              ORDER BY expiry NULLS LAST, received_at FOR UPDATE""", (facility_id, medicine_id, today)).fetchall()
    if sum(b["quantity"] for b in batches) < quantity:
        raise HttpError(409, "Not enough in-date stock. Expired batches cannot be dispensed.")
    remaining, used = quantity, []
    for batch in batches:
        if remaining <= 0:
            break
        take = min(remaining, batch["quantity"])
        conn.execute("UPDATE medicine_batches SET quantity=quantity-%s WHERE id=%s", (take, batch["id"]))
        conn.execute("INSERT INTO stock_movements(facility_id,medicine_id,quantity_delta,reason,created_by,batch_id) VALUES(%s,%s,%s,%s,%s,%s)",
                     (facility_id, medicine_id, -take, reason, actor_id, batch["id"]))
        used.append({"batch_id": str(batch["id"]), "quantity": take})
        remaining -= take
    sync_medicine_stock(conn, facility_id, medicine_id)
    return used


def map_batch(row):
    return {"id": str(row["id"]), "medicineId": str(row["medicine_id"]), "medicine": row["medicine_name"], "unit": row["unit"],
            "batch": row["batch_number"], "expiry": row["expiry"].isoformat() if row["expiry"] else "",
            "quantity": row["quantity"], "unitCost": float(row["unit_cost_kes"]),
            "received": row["received_at"].astimezone(TZ).date().isoformat()}


TRIAGE_LEVELS = ("Emergency", "Urgent", "Routine")


def assign_queue_number(conn, facility_id):
    today = now_local().date()
    conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", ("queue:" + str(facility_id) + ":" + today.isoformat(),))
    number = conn.execute("SELECT COALESCE(max(queue_number),0)+1 AS n FROM appointments WHERE facility_id=%s AND queue_date=%s",
                          (facility_id, today)).fetchone()["n"]
    return number, today


def public_queue(conn, facility_id):
    today = now_local().date()
    rows = conn.execute("""SELECT queue_number,room,called_at,triage_level,checked_in_at FROM appointments
                           WHERE facility_id=%s AND queue_date=%s AND status='Checked in' AND queue_number IS NOT NULL""",
                        (facility_id, today)).fetchall()
    serving = sorted([r for r in rows if r["called_at"]], key=lambda r: r["called_at"], reverse=True)[:6]
    waiting = sorted([r for r in rows if not r["called_at"]],
                     key=lambda r: (TRIAGE_LEVELS.index(r["triage_level"]) if r["triage_level"] in TRIAGE_LEVELS else 2, r["checked_in_at"] or datetime.max.replace(tzinfo=TZ)))
    return {"nowServing": [{"number": r["queue_number"], "room": r["room"] or ""} for r in serving],
            "waiting": [r["queue_number"] for r in waiting], "updated": now_local().strftime("%H:%M")}


def normalize_diagnosis(text):
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    cleaned = re.sub(r"^DEMO\s*·\s*", "DEMO · ", cleaned)
    return cleaned[:120] or "Not recorded"


def moh_report(conn, facility_id, year, month):
    start = date(year, month, 1)
    end = date(year + (month == 12), month % 12 + 1, 1)
    start_at, end_at = datetime.combine(start, time.min, TZ), datetime.combine(end, time.min, TZ)
    rows = conn.execute("""SELECT e.patient_id,e.encounter_at,e.diagnosis,p.sex,p.date_of_birth,
                                  (SELECT min(x.encounter_at) FROM encounters x WHERE x.facility_id=e.facility_id AND x.patient_id=e.patient_id) AS first_at
                           FROM encounters e JOIN patients p ON p.facility_id=e.facility_id AND p.id=e.patient_id
                           WHERE e.facility_id=%s AND e.encounter_at>=%s AND e.encounter_at<%s""", (facility_id, start_at, end_at)).fetchall()
    under, over, unknown_age = {}, {}, 0
    workload = {"visits": len(rows), "under5New": 0, "under5Revisit": 0, "over5New": 0, "over5Revisit": 0, "ageNotRecorded": 0}
    for r in rows:
        day = r["encounter_at"].astimezone(TZ).date()
        age = age_on(r["date_of_birth"], day)
        is_new = r["first_at"] == r["encounter_at"]
        key = normalize_diagnosis(r["diagnosis"])
        if age is None:
            unknown_age += 1
            workload["ageNotRecorded"] += 1
            continue
        if age < 5:
            workload["under5New" if is_new else "under5Revisit"] += 1
            bucket = under.setdefault(key.lower(), {"diagnosis": key, "male": 0, "female": 0, "other": 0, "total": 0})
            bucket["male" if r["sex"] == "Male" else "female" if r["sex"] == "Female" else "other"] += 1
        else:
            workload["over5New" if is_new else "over5Revisit"] += 1
            bucket = over.setdefault(key.lower(), {"diagnosis": key, "age5to59": 0, "age60plus": 0, "total": 0})
            bucket["age60plus" if age >= 60 else "age5to59"] += 1
        bucket["total"] += 1
    counts = conn.execute("""SELECT
        (SELECT count(*) FROM lab_requests WHERE facility_id=%s AND requested_at>=%s AND requested_at<%s) AS labs_requested,
        (SELECT count(*) FROM lab_requests WHERE facility_id=%s AND validated_at>=%s AND validated_at<%s) AS labs_validated,
        (SELECT count(*) FROM prescriptions WHERE facility_id=%s AND created_at>=%s AND created_at<%s) AS rx_written,
        (SELECT count(*) FROM prescriptions WHERE facility_id=%s AND dispensed_at>=%s AND dispensed_at<%s) AS rx_dispensed,
        (SELECT count(*) FROM anc_contacts WHERE facility_id=%s AND visit_date>=%s AND visit_date<%s) AS anc_contacts,
        (SELECT count(*) FROM immunisations WHERE facility_id=%s AND given_on>=%s AND given_on<%s) AS immunisations,
        (SELECT count(*) FROM growth_records WHERE facility_id=%s AND measured_on>=%s AND measured_on<%s) AS growth""",
        (facility_id, start_at, end_at, facility_id, start_at, end_at, facility_id, start_at, end_at, facility_id, start_at, end_at,
         facility_id, start, end, facility_id, start, end, facility_id, start, end)).fetchone()
    workload.update({"labTestsRequested": counts["labs_requested"], "labTestsValidated": counts["labs_validated"],
                     "prescriptionsWritten": counts["rx_written"], "prescriptionsDispensed": counts["rx_dispensed"],
                     "ancContacts": counts["anc_contacts"], "immunisationsGiven": counts["immunisations"], "growthMeasurements": counts["growth"]})
    order = lambda d: sorted(d.values(), key=lambda x: (-x["total"], x["diagnosis"].lower()))
    return {"period": {"year": year, "month": month, "start": start.isoformat(), "end": (end - timedelta(days=1)).isoformat()},
            "moh705A": {"rows": order(under), "total": sum(x["total"] for x in under.values())},
            "moh705B": {"rows": order(over), "total": sum(x["total"] for x in over.values())},
            "moh717": workload, "ageNotRecorded": unknown_age,
            "note": "Computed from AFYACORE records for entry into KHIS. Verify against facility registers before submission."}


def run_due_reminders(conn, auth, environ, limit=200):
    facility_id, facility_name = auth["facility_id"], auth["facility_name"]
    today = now_local().date()
    summary = {"sent": 0, "testOnly": 0, "failed": 0, "skippedNoConsent": 0, "alreadySent": 0}
    jobs = []
    for r in conn.execute("""SELECT a.id,a.patient_id,a.scheduled_at,p.first_name FROM appointments a JOIN patients p ON p.facility_id=a.facility_id AND p.id=a.patient_id
                             WHERE a.facility_id=%s AND a.status='Scheduled' AND (a.scheduled_at AT TIME ZONE %s)::date=%s""",
                          (facility_id, TZ.key, today + timedelta(days=1))).fetchall():
        local = r["scheduled_at"].astimezone(TZ)
        jobs.append((r["patient_id"], "appointment_reminder", render_sms("appointment_reminder", r["first_name"], facility_name, local.date(), local.strftime("%H:%M")), "appt:" + str(r["id"])))
    for r in conn.execute("""SELECT a.id,a.patient_id,a.scheduled_at,p.first_name FROM appointments a JOIN patients p ON p.facility_id=a.facility_id AND p.id=a.patient_id
                             WHERE a.facility_id=%s AND a.status='No-show' AND a.scheduled_at>=now()-interval '7 days'""", (facility_id,)).fetchall():
        jobs.append((r["patient_id"], "missed_visit", render_sms("missed_visit", r["first_name"], facility_name, r["scheduled_at"].astimezone(TZ).date()), "missed:" + str(r["id"])))
    for r in conn.execute("""SELECT c.id,c.patient_id,c.next_due,p.first_name FROM care_enrollments c JOIN patients p ON p.facility_id=c.facility_id AND p.id=c.patient_id
                             WHERE c.facility_id=%s AND c.status='Active' AND c.next_due BETWEEN %s AND %s""", (facility_id, today, today + timedelta(days=3))).fetchall():
        jobs.append((r["patient_id"], "followup_due", render_sms("followup_due", r["first_name"], facility_name, r["next_due"]), "care:" + str(r["id"]) + ":" + r["next_due"].isoformat()))
    for r in conn.execute("""SELECT l.id,l.patient_id,p.first_name FROM lab_requests l JOIN patients p ON p.facility_id=l.facility_id AND p.id=l.patient_id
                             WHERE l.facility_id=%s AND l.status='Validated' AND l.validated_at>=now()-interval '3 days'""", (facility_id,)).fetchall():
        jobs.append((r["patient_id"], "results_ready", render_sms("results_ready", r["first_name"], facility_name), "lab:" + str(r["id"])))
    children = conn.execute("""SELECT id,first_name,date_of_birth FROM patients WHERE facility_id=%s AND communication_consent
                               AND date_of_birth IS NOT NULL AND date_of_birth>=%s""", (facility_id, today - timedelta(days=730))).fetchall()
    for child in children:
        given = {r["vaccine_code"] for r in conn.execute("SELECT vaccine_code FROM immunisations WHERE facility_id=%s AND patient_id=%s", (facility_id, child["id"])).fetchall()}
        due_dates = sorted({child["date_of_birth"] + timedelta(days=d) for code, _, d in KEPI_SCHEDULE if code not in given
                            and today <= child["date_of_birth"] + timedelta(days=d) <= today + timedelta(days=3)})
        if due_dates:
            jobs.append((child["id"], "immunisation_due", render_sms("immunisation_due", child["first_name"], facility_name, due_dates[0]), "imm:" + str(child["id"]) + ":" + due_dates[0].isoformat()))
    for patient_id, template, body, key in jobs[:limit]:
        try:
            outcome = deliver_sms(conn, auth, environ, patient_id, template, body, dedupe_key=key)
        except HttpError:
            summary["skippedNoConsent"] += 1
            continue
        if outcome.get("skipped"):
            summary["alreadySent"] += 1
        else:
            summary[{"Sent": "sent", "Test-only": "testOnly"}.get(outcome["status"], "failed")] += 1
    return summary


def mch_patient(conn, facility_id, patient_id):
    person = conn.execute("SELECT id,sex,date_of_birth FROM patients WHERE facility_id=%s AND id=%s", (facility_id, patient_id)).fetchone()
    if not person:
        raise HttpError(404, "Patient record not found.")
    today = now_local().date()
    result = {"patientId": str(patient_id), "sex": person["sex"], "dob": person["date_of_birth"].isoformat() if person["date_of_birth"] else "",
              "ageMonths": ((today.year - person["date_of_birth"].year) * 12 + today.month - person["date_of_birth"].month - (today.day < person["date_of_birth"].day)) if person["date_of_birth"] else None,
              "anc": None, "growth": [], "immunisations": []}
    profile = conn.execute("SELECT * FROM anc_profiles WHERE facility_id=%s AND patient_id=%s ORDER BY (status='Active') DESC, created_at DESC LIMIT 1",
                           (facility_id, patient_id)).fetchone()
    if profile:
        contacts = {r["contact_number"]: r["visit_date"] for r in conn.execute("SELECT contact_number,visit_date FROM anc_contacts WHERE facility_id=%s AND profile_id=%s", (facility_id, profile["id"])).fetchall()}
        result["anc"] = {"id": str(profile["id"]), "lmp": profile["lmp"].isoformat(), "edd": profile["edd"].isoformat(),
                         "gravida": profile["gravida"], "parity": profile["parity"], "status": profile["status"], "notes": profile["notes"],
                         "gestationWeeks": max(0, (today - profile["lmp"]).days // 7), "schedule": anc_schedule(profile["lmp"], contacts, today)}
    result["growth"] = [{"date": r["measured_on"].isoformat(), "weight": float(r["weight_kg"]) if r["weight_kg"] is not None else None,
                         "height": float(r["height_cm"]) if r["height_cm"] is not None else None, "muac": float(r["muac_cm"]) if r["muac_cm"] is not None else None,
                         "ageMonths": round((r["measured_on"] - person["date_of_birth"]).days / 30.4375, 1) if person["date_of_birth"] else None}
                        for r in conn.execute("SELECT measured_on,weight_kg,height_cm,muac_cm FROM growth_records WHERE facility_id=%s AND patient_id=%s ORDER BY measured_on", (facility_id, patient_id)).fetchall()]
    if person["date_of_birth"]:
        given = {r["vaccine_code"]: r for r in conn.execute("SELECT vaccine_code,given_on,batch FROM immunisations WHERE facility_id=%s AND patient_id=%s", (facility_id, patient_id)).fetchall()}
        result["immunisations"] = kepi_schedule(person["date_of_birth"], given, today)
    return result


def mch_overview(conn, facility_id):
    today = now_local().date()
    anc = []
    for profile in conn.execute("""SELECT a.id,a.patient_id,a.lmp,a.edd,a.gravida,a.parity,p.first_name,p.last_name,p.patient_number
                                   FROM anc_profiles a JOIN patients p ON p.facility_id=a.facility_id AND p.id=a.patient_id
                                   WHERE a.facility_id=%s AND a.status='Active' ORDER BY a.edd LIMIT 200""", (facility_id,)).fetchall():
        contacts = {r["contact_number"]: r["visit_date"] for r in conn.execute("SELECT contact_number,visit_date FROM anc_contacts WHERE facility_id=%s AND profile_id=%s", (facility_id, profile["id"])).fetchall()}
        schedule = anc_schedule(profile["lmp"], contacts, today)
        upcoming = next((s for s in schedule if s["status"] != "Done"), None)
        anc.append({"id": str(profile["id"]), "patientId": str(profile["patient_id"]), "patientName": profile["first_name"] + " " + profile["last_name"],
                    "patientNumber": profile["patient_number"], "edd": profile["edd"].isoformat(), "gestationWeeks": max(0, (today - profile["lmp"]).days // 7),
                    "contactsDone": len(contacts), "next": upcoming, "overdue": sum(1 for s in schedule if s["status"] == "Overdue")})
    children = []
    for child in conn.execute("""SELECT id,first_name,last_name,patient_number,date_of_birth,sex FROM patients
                                 WHERE facility_id=%s AND date_of_birth IS NOT NULL AND date_of_birth>%s ORDER BY date_of_birth DESC LIMIT 300""",
                              (facility_id, today - timedelta(days=5 * 365 + 1))).fetchall():
        given = {r["vaccine_code"]: r for r in conn.execute("SELECT vaccine_code,given_on,batch FROM immunisations WHERE facility_id=%s AND patient_id=%s", (facility_id, child["id"])).fetchall()}
        schedule = kepi_schedule(child["date_of_birth"], given, today)
        next_dose = next((s for s in schedule if s["status"] in ("Overdue", "Due", "Upcoming")), None)
        children.append({"patientId": str(child["id"]), "patientName": child["first_name"] + " " + child["last_name"], "patientNumber": child["patient_number"],
                         "dob": child["date_of_birth"].isoformat(), "sex": child["sex"], "given": len(given),
                         "overdue": sum(1 for s in schedule if s["status"] == "Overdue"), "due": sum(1 for s in schedule if s["status"] == "Due"), "next": next_dose})
    return {"anc": anc, "children": children, "scheduleNote": "Immunisation dates follow the Kenya KEPI routine schedule. Confirm against the current Ministry of Health schedule."}


def positive_number(data, key, label, low, high, required=False):
    raw = data.get(key)
    if raw in (None, ""):
        if required:
            raise HttpError(400, label + " is required.")
        return None
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise HttpError(400, label + " must be a number.")
    if not low <= value <= high:
        raise HttpError(400, label + " must be between " + str(low) + " and " + str(high) + ".")
    return value


def whole(data, key, label, low, high, default=None):
    raw = data.get(key, default)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise HttpError(400, label + " must be a whole number.")
    if not low <= value <= high:
        raise HttpError(400, label + " must be between " + str(low) + " and " + str(high) + ".")
    return value


def kenya_endpoint(conn, auth, environ, method, path, parts, data):
    """Endpoints for M-Pesa, SHA claims, SMS, stock batches, triage queue, MOH reports and MCH. Returns None when not matched."""
    facility_id = auth["facility_id"]
    query = parse_qs(environ.get("QUERY_STRING", ""))

    if path == "/api/integrations" and method == "GET":
        require_auth(auth)
        return integration_status(facility_cfg(conn, auth))

    if path == "/api/integrations/settings" and method == "GET":
        require_permission(auth, "integrations.manage")
        return integration_settings_view(conn, facility_id)

    if path == "/api/integrations/settings" and method == "PATCH":
        require_permission(auth, "integrations.manage")
        section = data.get("section")
        if section not in ("mpesa", "sms"):
            raise HttpError(400, "Choose the M-Pesa or SMS settings.")
        values = data.get("values") or {}
        clear = data.get("clear") or []
        if not isinstance(values, dict) or not isinstance(clear, list):
            raise HttpError(400, "The settings could not be read.")
        changed, cleared = [], []
        for name in clear:
            if name not in INTEGRATION_FIELDS or INTEGRATION_FIELDS[name][0] != section:
                raise HttpError(400, "Unknown setting.")
            if conn.execute("DELETE FROM integration_settings WHERE facility_id=%s AND setting_key=%s RETURNING 1", (facility_id, name)).fetchone():
                cleared.append(name)
        for name, raw in values.items():
            if name not in INTEGRATION_FIELDS or INTEGRATION_FIELDS[name][0] != section:
                raise HttpError(400, "Unknown setting.")
            if name in clear:
                continue
            value = str(raw if raw is not None else "").strip()
            if not value:
                continue  # blank keeps whatever is saved
            validate_integration_value(name, value)
            secret = INTEGRATION_FIELDS[name][1]
            stored = encrypt_secret(facility_id, name, value) if secret else value
            hint = value[-4:] if secret else ""
            if not secret:
                prior = conn.execute("SELECT setting_value FROM integration_settings WHERE facility_id=%s AND setting_key=%s", (facility_id, name)).fetchone()
                if prior and prior["setting_value"] == value:
                    continue
            conn.execute("""INSERT INTO integration_settings(facility_id,setting_key,setting_value,is_secret,hint,updated_by)
                            VALUES(%s,%s,%s,%s,%s,%s)
                            ON CONFLICT (facility_id,setting_key) DO UPDATE SET setting_value=EXCLUDED.setting_value,
                              is_secret=EXCLUDED.is_secret,hint=EXCLUDED.hint,updated_by=EXCLUDED.updated_by,updated_at=now()""",
                         (facility_id, name, stored, secret, hint, auth["user_id"]))
            changed.append(name)
        if changed or cleared:
            audit(conn, auth, environ, "integration_settings_updated", "facility", facility_id, {"section": section, "changed": changed, "cleared": cleared})
        return {"ok": True, "changed": changed, "cleared": cleared, **integration_settings_view(conn, facility_id)}

    if path == "/api/integrations/test" and method == "POST":
        require_permission(auth, "integrations.manage")
        section = data.get("section")
        cfg = facility_cfg(conn, auth)
        v = cfg["values"]
        if section == "mpesa":
            if not v.get("MPESA_CONSUMER_KEY") or not v.get("MPESA_CONSUMER_SECRET"):
                return {"ok": False, "message": "Add the consumer key and consumer secret first."}
            production = v.get("MPESA_ENV") == "production"
            base = "https://api.safaricom.co.ke" if production else "https://sandbox.safaricom.co.ke"
            basic = base64.b64encode((v["MPESA_CONSUMER_KEY"] + ":" + v["MPESA_CONSUMER_SECRET"]).encode()).decode()
            ok, status, body = http_probe(base + "/oauth/v1/generate?grant_type=client_credentials", {"Authorization": "Basic " + basic})
            ok = ok and bool(body and body.get("access_token"))
            audit(conn, auth, environ, "integration_test", "facility", facility_id, {"section": "mpesa", "environment": "production" if production else "sandbox", "ok": ok, "http_status": status})
            if ok:
                missing = [label for key, label in (("MPESA_SHORTCODE", "shortcode"), ("MPESA_PASSKEY", "passkey"), ("MPESA_CALLBACK_URL", "callback URL")) if not v.get(key)]
                note = " Add the " + ", ".join(missing) + " to start sending payment prompts." if missing else ""
                return {"ok": True, "message": "Connected to Daraja " + ("production" if production else "sandbox") + ". The keys were accepted." + note}
            if status in (400, 401, 403):
                return {"ok": False, "message": "Daraja rejected the consumer key or secret (HTTP " + str(status) + "). Check that they belong to the " + ("production" if production else "sandbox") + " app."}
            return {"ok": False, "message": "Daraja could not be reached" + (" (HTTP " + str(status) + ")" if status else "") + ". Check the server's internet connection and try again."}
        if section == "sms":
            if not v.get("AT_USERNAME") or not v.get("AT_API_KEY"):
                return {"ok": False, "message": "Add the Africa's Talking username and API key first."}
            username = v["AT_USERNAME"]
            host = "https://api.sandbox.africastalking.com" if username == "sandbox" else "https://api.africastalking.com"
            ok, status, body = http_probe(host + "/version1/user?" + urllib.parse.urlencode({"username": username}), {"apiKey": v["AT_API_KEY"]})
            balance = ""
            try:
                balance = str(body["UserData"]["balance"])[:40]
            except (TypeError, KeyError):
                ok = False
            result = {"ok": ok}
            if ok:
                result["message"] = "Connected to Africa's Talking" + (" sandbox" if username == "sandbox" else "") + ". Balance: " + balance + "."
                if v.get("SMS_PROVIDER") != "africastalking":
                    result["message"] += " SMS is still in test mode: set the provider to Africa's Talking and save to start sending."
            elif status in (400, 401, 403):
                result["message"] = "Africa's Talking rejected the username or API key (HTTP " + str(status) + ")."
            else:
                result["message"] = "Africa's Talking could not be reached" + (" (HTTP " + str(status) + ")" if status else "") + ". Check the server's internet connection."
            test_to = str(data.get("test_phone") or "").strip()
            if ok and test_to:
                phone = normalize_msisdn(test_to)
                sent, _ref, error = africastalking_send(phone, "AFYACORE test message from " + auth["facility_name"][:60] + ". No action needed.", cfg)
                result["testSms"] = "Test SMS sent to " + phone[:6] + "***" + phone[-3:] + "." if sent == "Sent" else "The test SMS was not accepted: " + (error or "provider error") + "."
            audit(conn, auth, environ, "integration_test", "facility", facility_id, {"section": "sms", "ok": ok, "http_status": status, "test_sms": bool(test_to)})
            return result
        raise HttpError(400, "Choose the M-Pesa or SMS settings.")

    # --- M-Pesa ---------------------------------------------------------
    if len(parts) == 4 and parts[:2] == ["api", "invoices"] and parts[3] == "mpesa" and method == "POST":
        require_permission(auth, "mpesa.request")
        invoice = conn.execute("SELECT id,amount_kes,amount_paid_kes,status FROM invoices WHERE facility_id=%s AND id=%s FOR UPDATE", (facility_id, parts[2])).fetchone()
        if not invoice: raise HttpError(404, "Invoice not found.")
        if invoice["status"] != "Pending": raise HttpError(409, "Only unpaid invoices can be sent to M-Pesa.")
        balance = int(invoice["amount_kes"]) - int(invoice["amount_paid_kes"])
        phone = normalize_msisdn(data.get("phone"))
        amount = whole(data, "amount", "Amount", 1, 250000, balance)
        if amount > balance: raise HttpError(400, "The amount is more than the invoice balance of KES " + str(balance) + ".")
        if conn.execute("SELECT 1 FROM mpesa_payments WHERE facility_id=%s AND invoice_id=%s AND status='Pending' AND created_at>now()-interval '2 minutes'", (facility_id, invoice["id"])).fetchone():
            raise HttpError(409, "A payment prompt was sent less than two minutes ago. Wait for it to finish before sending another.")
        cfg = facility_cfg(conn, auth)
        mode = mpesa_mode(cfg)
        if mode == "stub":
            merchant, checkout = "STUB-" + secrets.token_hex(6), "ws_STUB_" + uuid.uuid4().hex
        else:
            merchant, checkout = mpesa_stk_push(mode, phone, amount, "INV" + str(invoice["id"])[:8].upper(), "Invoice " + str(invoice["id"])[:5], cfg)
        row = conn.execute("""INSERT INTO mpesa_payments(facility_id,invoice_id,phone,amount_kes,mode,merchant_request_id,checkout_request_id,requested_by)
                              VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING *""", (facility_id, invoice["id"], phone, amount, mode, merchant, checkout, auth["user_id"])).fetchone()
        audit(conn, auth, environ, "mpesa_stk_requested", "invoice", invoice["id"], {"payment_id": str(row["id"]), "amount_kes": amount, "mode": mode})
        return {"payment": map_mpesa(row), "testMode": mode == "stub"}, 201

    if len(parts) == 3 and parts[:2] == ["api", "mpesa"] and method == "GET":
        require_permission(auth, "billing.read")
        row = conn.execute("SELECT * FROM mpesa_payments WHERE facility_id=%s AND id=%s", (facility_id, parts[2])).fetchone()
        if not row: raise HttpError(404, "Payment request not found.")
        return {"payment": map_mpesa(row)}

    if len(parts) == 4 and parts[:2] == ["api", "mpesa"] and parts[3] == "simulate" and method == "POST":
        require_permission(auth, "mpesa.simulate")
        row = conn.execute("SELECT * FROM mpesa_payments WHERE facility_id=%s AND id=%s", (facility_id, parts[2])).fetchone()
        if not row: raise HttpError(404, "Payment request not found.")
        if row["mode"] != "stub": raise HttpError(409, "Only test-mode payment requests can be simulated.")
        outcome = data.get("outcome", "success")
        if outcome not in ("success", "cancelled"): raise HttpError(400, "Choose success or cancelled.")
        amount = whole(data, "amount", "Amount", 1, int(row["amount_kes"]), int(row["amount_kes"]))
        payload = {"Body": {"stkCallback": {"MerchantRequestID": row["merchant_request_id"], "CheckoutRequestID": row["checkout_request_id"],
                   "ResultCode": 0 if outcome == "success" else 1032, "ResultDesc": "TEST MODE: simulated " + outcome,
                   "CallbackMetadata": {"Item": [{"Name": "Amount", "Value": amount}, {"Name": "MpesaReceiptNumber", "Value": "TEST" + secrets.token_hex(3).upper()},
                                                 {"Name": "PhoneNumber", "Value": int(row["phone"])}]} if outcome == "success" else None}}}
        audit(conn, auth, environ, "mpesa_payment_simulated", "mpesa_payment", row["id"], {"outcome": outcome, "amount_kes": amount})
        return apply_mpesa_result(conn, parse_stk_callback(payload))

    # --- SHA --------------------------------------------------------------
    if len(parts) == 4 and parts[:2] == ["api", "patients"] and parts[3] == "sha" and method == "PATCH":
        require_permission(auth, "sha.eligibility")
        patient_id = normalize_patient_id(conn, facility_id, parts[2])
        member = optional_text(data, "member_number", 40).upper()
        if member and not re.fullmatch(r"[A-Z0-9-]{4,40}", member): raise HttpError(400, "Enter a valid SHA member number.")
        manual = data.get("manual_result")
        if manual not in (None, "", "Eligible", "Not eligible"): raise HttpError(400, "Record the manual check as Eligible or Not eligible.")
        status = manual or sha_eligibility_check(member)
        if not member: status = "Not checked"
        conn.execute("UPDATE patients SET sha_member_number=%s,sha_eligibility=%s,sha_checked_at=now() WHERE facility_id=%s AND id=%s", (member, status, facility_id, patient_id))
        audit(conn, auth, environ, "sha_eligibility_recorded", "patient", patient_id, {"status": status, "method": "manual" if manual else "check"})
        return {"ok": True, "eligibility": status, "checkMode": "manual"}

    if path == "/api/claims" and method == "POST":
        require_permission(auth, "claims.write")
        try: encounter_id = uuid.UUID(data.get("encounter_id"))
        except (ValueError, TypeError, AttributeError): raise HttpError(400, "Select the visit this claim is for.")
        encounter = conn.execute("SELECT e.id,e.patient_id,e.diagnosis,p.sha_member_number FROM encounters e JOIN patients p ON p.facility_id=e.facility_id AND p.id=e.patient_id WHERE e.facility_id=%s AND e.id=%s",
                                 (facility_id, encounter_id)).fetchone()
        if not encounter: raise HttpError(404, "Visit not found.")
        icd = required_text(data, "icd10_code", "ICD-10 code", 10).upper()
        if not ICD10_PATTERN.fullmatch(icd): raise HttpError(400, "Enter an ICD-10 code such as J06.9.")
        services = data.get("services")
        if not isinstance(services, list) or not 1 <= len(services) <= 30: raise HttpError(400, "Add at least one service line.")
        lines = []
        for item in services:
            if not isinstance(item, dict): raise HttpError(400, "Invalid service line.")
            desc = required_text(item, "description", "Service description", 160)
            amount = whole(item, "amount", "Service amount", 1, 10_000_000)
            lines.append({"description": desc, "amount": amount})
        total = sum(x["amount"] for x in lines)
        claim_number = "CLM-" + now_local().strftime("%Y%m") + "-" + secrets.token_hex(3).upper()
        row = conn.execute("""INSERT INTO sha_claims(facility_id,claim_number,patient_id,encounter_id,member_number,diagnosis,icd10_code,services,amount_claimed_kes,created_by)
                              VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s,%s) RETURNING id""",
                           (facility_id, claim_number, encounter["patient_id"], encounter["id"], encounter["sha_member_number"],
                            optional_text(data, "diagnosis", 240) or encounter["diagnosis"], icd, json.dumps(lines), total, auth["user_id"])).fetchone()
        audit(conn, auth, environ, "claim_created", "sha_claim", row["id"], {"amount_kes": total, "lines": len(lines)})
        return {"ok": True, "id": str(row["id"]), "claimNumber": claim_number, "amount": total}, 201

    if len(parts) == 4 and parts[:2] == ["api", "claims"] and parts[3] == "status" and method == "PATCH":
        require_permission(auth, "claims.write")
        claim = conn.execute("SELECT id,status,amount_claimed_kes,member_number FROM sha_claims WHERE facility_id=%s AND id=%s FOR UPDATE", (facility_id, parts[2])).fetchone()
        if not claim: raise HttpError(404, "Claim not found.")
        status = data.get("status")
        allowed = {"Draft": {"Submitted"}, "Submitted": {"Approved", "Rejected"}, "Approved": {"Paid"}, "Rejected": {"Draft"}}
        if status not in allowed.get(claim["status"], set()): raise HttpError(409, "That claim status change is not allowed.")
        reason, paid = "", None
        if status == "Submitted" and not claim["member_number"]: raise HttpError(409, "Record the patient's SHA member number before submitting.")
        if status == "Rejected": reason = required_text(data, "rejection_reason", "Rejection reason", 500)
        if status == "Paid": paid = whole(data, "amount_paid", "Paid amount", 0, int(claim["amount_claimed_kes"]), int(claim["amount_claimed_kes"]))
        conn.execute("""UPDATE sha_claims SET status=%s,updated_at=now(),
                          rejection_reason=CASE WHEN %s='Rejected' THEN %s WHEN %s='Draft' THEN '' ELSE rejection_reason END,
                          amount_paid_kes=CASE WHEN %s='Paid' THEN %s ELSE amount_paid_kes END,
                          submitted_at=CASE WHEN %s='Submitted' THEN now() ELSE submitted_at END,
                          decided_at=CASE WHEN %s IN ('Approved','Rejected') THEN now() ELSE decided_at END,
                          paid_at=CASE WHEN %s='Paid' THEN now() ELSE paid_at END
                        WHERE id=%s""", (status, status, reason, status, status, paid, status, status, status, claim["id"]))
        audit(conn, auth, environ, "claim_status_changed", "sha_claim", claim["id"], {"from": claim["status"], "to": status})
        return {"ok": True, "status": status}

    if len(parts) == 4 and parts[:2] == ["api", "claims"] and parts[3] == "export" and method == "GET":
        require_permission(auth, "claims.read")
        row = conn.execute("""SELECT c.*,p.first_name,p.last_name,p.patient_number FROM sha_claims c JOIN patients p ON p.id=c.patient_id AND p.facility_id=c.facility_id
                              WHERE c.facility_id=%s AND c.id=%s""", (facility_id, parts[2])).fetchone()
        if not row: raise HttpError(404, "Claim not found.")
        claim = map_claim(row)
        fmt = query.get("format", ["json"])[0]
        document = {"facility": {"code": auth["facility_code"], "name": auth["facility_name"]}, "claim": claim,
                    "note": "Prepared by AFYACORE for submission through the SHA channel your facility uses. Not an SHA-certified submission."}
        if fmt == "csv":
            def cell(v):
                text = str(v if v is not None else "")
                if text[:1] in ("=", "+", "-", "@"): text = "'" + text
                return '"' + text.replace('"', '""') + '"'
            head = ["claim_number", "facility_code", "patient_number", "patient_name", "member_number", "icd10_code", "diagnosis", "service", "amount_kes", "status"]
            lines = [",".join(head)] + [",".join(cell(v) for v in (claim["claimNumber"], auth["facility_code"], claim["patientNumber"], claim["patientName"], claim["memberNumber"], claim["icd10"], claim["diagnosis"], s["description"], s["amount"], claim["status"])) for s in claim["services"]]
            content, mime, ext = "\r\n".join(lines) + "\r\n", "text/csv", "csv"
        elif fmt == "json":
            content, mime, ext = json.dumps(document, indent=2), "application/json", "json"
        else:
            raise HttpError(400, "Choose json or csv.")
        audit(conn, auth, environ, "claim_exported", "sha_claim", row["id"], {"format": fmt})
        return {"filename": claim["claimNumber"] + "." + ext, "mime": mime, "content": content}

    # --- SMS --------------------------------------------------------------
    if path == "/api/sms/send" and method == "POST":
        require_permission(auth, "sms.send")
        patient_id = normalize_patient_id(conn, facility_id, data.get("patient_id"))
        template = data.get("template")
        person = conn.execute("SELECT first_name FROM patients WHERE facility_id=%s AND id=%s", (facility_id, patient_id)).fetchone()
        when = parse_date(data["date"], "Date") if data.get("date") else None
        if template in ("appointment_reminder", "missed_visit", "immunisation_due", "followup_due") and not when:
            raise HttpError(400, "Choose the date for this message.")
        at_time = optional_text(data, "time", 5)
        if at_time and not re.fullmatch(r"\d{2}:\d{2}", at_time): raise HttpError(400, "Enter the time as HH:MM.")
        body = render_sms(template, person["first_name"], auth["facility_name"], when, at_time or "the booked time")
        return deliver_sms(conn, auth, environ, patient_id, template, body)

    if len(parts) == 4 and parts[:2] == ["api", "communications"] and parts[3] == "send" and method == "POST":
        require_permission(auth, "sms.send")
        message = conn.execute("SELECT id,patient_id,channel,message,status FROM patient_messages WHERE facility_id=%s AND id=%s FOR UPDATE", (facility_id, parts[2])).fetchone()
        if not message: raise HttpError(404, "Reminder not found.")
        if message["status"] != "Queued": raise HttpError(409, "Only queued reminders can be sent.")
        if message["channel"] != "SMS": raise HttpError(409, "Only SMS reminders can be sent. WhatsApp is not connected.")
        if sms_text_is_clinical(conn, facility_id, message["patient_id"], message["message"]):
            raise HttpError(400, "This reminder appears to include a diagnosis or result. Edit it to use non-clinical wording.")
        return deliver_sms(conn, auth, environ, message["patient_id"], "custom", message["message"], dedupe_key="msg:" + str(message["id"]), message_id=message["id"])

    if path == "/api/sms/run-due" and method == "POST":
        require_permission(auth, "sms.send")
        summary = run_due_reminders(conn, auth, environ)
        audit(conn, auth, environ, "sms_due_run", "facility", facility_id, summary)
        return {"ok": True, "provider": sms_provider(facility_cfg(conn, auth)), **summary}

    if path == "/api/sms/templates" and method == "GET":
        require_permission(auth, "communications.read")
        return {"templates": [{"key": k, "label": v[0], "text": v[1]} for k, v in SMS_TEMPLATES.items()]}

    # --- Pharmacy batches -------------------------------------------------
    if len(parts) == 4 and parts[:2] == ["api", "medicines"] and parts[3] == "batches" and method == "POST":
        require_permission(auth, "pharmacy.write")
        medicine = conn.execute("SELECT id FROM medicines WHERE facility_id=%s AND id=%s FOR UPDATE", (facility_id, parts[2])).fetchone()
        if not medicine: raise HttpError(404, "Medicine not found.")
        batch_number = required_text(data, "batch_number", "Batch number", 60).upper()
        expiry = parse_date(data.get("expiry"), "Expiry date")
        quantity = whole(data, "quantity", "Quantity", 1, 1_000_000)
        cost = positive_number(data, "unit_cost", "Unit cost", 0, 10_000_000) or 0
        batch_id = receive_batch(conn, facility_id, medicine["id"], batch_number, expiry, quantity, cost, auth["user_id"], "Batch received " + batch_number)
        audit(conn, auth, environ, "stock_batch_received", "medicine", medicine["id"], {"batch_id": str(batch_id), "quantity": quantity})
        return {"ok": True, "batchId": str(batch_id)}, 201

    if len(parts) == 4 and parts[:2] == ["api", "medicines"] and parts[3] == "reorder" and method == "PATCH":
        require_permission(auth, "pharmacy.write")
        level = whole(data, "reorder", "Low-stock threshold", 0, 10_000_000)
        row = conn.execute("UPDATE medicines SET reorder_level=%s WHERE facility_id=%s AND id=%s RETURNING id", (level, facility_id, parts[2])).fetchone()
        if not row: raise HttpError(404, "Medicine not found.")
        audit(conn, auth, environ, "reorder_level_changed", "medicine", row["id"], {"reorder": level})
        return {"ok": True}

    if path == "/api/stock/movements" and method == "GET":
        require_permission(auth, "pharmacy.read")
        rows = conn.execute("""SELECT s.created_at,s.quantity_delta,s.reason,m.name,b.batch_number FROM stock_movements s
                               JOIN medicines m ON m.id=s.medicine_id AND m.facility_id=s.facility_id
                               LEFT JOIN medicine_batches b ON b.id=s.batch_id
                               WHERE s.facility_id=%s ORDER BY s.created_at DESC LIMIT 100""", (facility_id,)).fetchall()
        return {"items": [{"when": r["created_at"].astimezone(TZ).isoformat(), "delta": r["quantity_delta"], "reason": r["reason"],
                           "medicine": r["name"], "batch": r["batch_number"] or ""} for r in rows]}

    # --- Triage and queue -------------------------------------------------
    if len(parts) == 4 and parts[:2] == ["api", "appointments"] and parts[3] == "triage" and method == "PATCH":
        require_permission(auth, "triage.write")
        level = data.get("triage_level")
        if level not in TRIAGE_LEVELS: raise HttpError(400, "Select Emergency, Urgent or Routine triage.")
        row = conn.execute("UPDATE appointments SET triage_level=%s WHERE facility_id=%s AND id=%s AND status='Checked in' RETURNING id", (level, facility_id, parts[2])).fetchone()
        if not row: raise HttpError(404, "Checked-in appointment not found.")
        audit(conn, auth, environ, "triage_recorded", "appointment", row["id"], {"level": level})
        return {"ok": True}

    if len(parts) == 4 and parts[:2] == ["api", "appointments"] and parts[3] == "call" and method == "POST":
        require_permission(auth, "queue.call")
        room = required_text(data, "room", "Room", 40)
        row = conn.execute("UPDATE appointments SET called_at=now(),room=%s WHERE facility_id=%s AND id=%s AND status='Checked in' AND queue_number IS NOT NULL RETURNING id,queue_number",
                           (room, facility_id, parts[2])).fetchone()
        if not row: raise HttpError(404, "Checked-in patient with a queue number not found.")
        audit(conn, auth, environ, "queue_called", "appointment", row["id"], {"queue_number": row["queue_number"], "room": room})
        return {"ok": True, "queueNumber": row["queue_number"]}

    if path == "/api/queue-display/token" and method == "POST":
        require_permission(auth, "queue.display.manage")
        token = secrets.token_urlsafe(24)
        conn.execute("UPDATE facilities SET queue_display_token_hash=%s WHERE id=%s", (hash_token("queue:" + token), facility_id))
        audit(conn, auth, environ, "queue_display_token_issued", "facility", facility_id)
        return {"ok": True, "path": "/queue-display#t=" + token}

    if path == "/api/queue-display/preview" and method == "GET":
        require_permission(auth, "appointments.read")
        return public_queue(conn, facility_id)

    # --- MOH reports -----------------------------------------------------
    if path == "/api/moh" and method == "GET":
        require_permission(auth, "reports.moh")
        today = now_local().date()
        try:
            year = int(query.get("year", [today.year])[0]); month = int(query.get("month", [today.month])[0])
        except (TypeError, ValueError):
            raise HttpError(400, "Choose a valid month and year.")
        if not (2000 <= year <= today.year + 1 and 1 <= month <= 12): raise HttpError(400, "Choose a valid month and year.")
        report = moh_report(conn, facility_id, year, month)
        audit(conn, auth, environ, "moh_report_generated", "report", f"{year}-{month:02d}")
        return report

    # --- Maternal and child health -------------------------------------
    if path == "/api/mch/overview" and method == "GET":
        require_permission(auth, "mch.read")
        return mch_overview(conn, facility_id)

    if len(parts) == 4 and parts[:3] == ["api", "mch", "patients"] and method == "GET":
        require_permission(auth, "mch.read")
        patient_id = normalize_patient_id(conn, facility_id, parts[3])
        return mch_patient(conn, facility_id, patient_id)

    if path == "/api/mch/anc" and method == "POST":
        require_permission(auth, "mch.write")
        patient_id = normalize_patient_id(conn, facility_id, data.get("patient_id"))
        lmp = parse_date(data.get("lmp"), "Last menstrual period")
        today = now_local().date()
        if lmp > today or lmp < today - timedelta(days=300): raise HttpError(400, "The LMP must be within the last 300 days.")
        edd = lmp + timedelta(days=280)
        gravida = whole(data, "gravida", "Gravida", 1, 30)
        parity = whole(data, "parity", "Parity", 0, 30)
        if parity >= gravida: raise HttpError(400, "Parity must be lower than gravida for a current pregnancy.")
        existing = conn.execute("SELECT id FROM anc_profiles WHERE facility_id=%s AND patient_id=%s AND status='Active' FOR UPDATE", (facility_id, patient_id)).fetchone()
        if existing:
            conn.execute("UPDATE anc_profiles SET lmp=%s,edd=%s,gravida=%s,parity=%s,notes=%s,updated_at=now() WHERE id=%s",
                         (lmp, edd, gravida, parity, optional_text(data, "notes", 1000), existing["id"]))
            profile_id = existing["id"]
        else:
            profile_id = conn.execute("""INSERT INTO anc_profiles(facility_id,patient_id,lmp,edd,gravida,parity,notes,created_by)
                                         VALUES(%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",
                                      (facility_id, patient_id, lmp, edd, gravida, parity, optional_text(data, "notes", 1000), auth["user_id"])).fetchone()["id"]
        audit(conn, auth, environ, "anc_profile_saved", "anc_profile", profile_id)
        return {"ok": True, "id": str(profile_id), "edd": edd.isoformat()}, 201

    if len(parts) == 5 and parts[:3] == ["api", "mch", "anc"] and parts[4] == "contacts" and method == "POST":
        require_permission(auth, "mch.write")
        profile = conn.execute("SELECT id,lmp FROM anc_profiles WHERE facility_id=%s AND id=%s AND status='Active'", (facility_id, parts[3])).fetchone()
        if not profile: raise HttpError(404, "Active ANC profile not found.")
        number = whole(data, "contact_number", "Contact number", 1, 8)
        visit = parse_date(data.get("visit_date") or now_local().date().isoformat(), "Visit date")
        if visit < profile["lmp"] or visit > now_local().date(): raise HttpError(400, "The visit date must be between the LMP and today.")
        conn.execute("""INSERT INTO anc_contacts(facility_id,profile_id,contact_number,visit_date,recorded_by) VALUES(%s,%s,%s,%s,%s)
                        ON CONFLICT (facility_id,profile_id,contact_number) DO UPDATE SET visit_date=EXCLUDED.visit_date""",
                     (facility_id, profile["id"], number, visit, auth["user_id"]))
        audit(conn, auth, environ, "anc_contact_recorded", "anc_profile", profile["id"], {"contact": number})
        return {"ok": True}

    if len(parts) == 5 and parts[:3] == ["api", "mch", "anc"] and parts[4] == "status" and method == "PATCH":
        require_permission(auth, "mch.write")
        status = data.get("status")
        if status not in ("Delivered", "Closed"): raise HttpError(400, "Choose Delivered or Closed.")
        row = conn.execute("UPDATE anc_profiles SET status=%s,updated_at=now() WHERE facility_id=%s AND id=%s AND status='Active' RETURNING id", (status, facility_id, parts[3])).fetchone()
        if not row: raise HttpError(404, "Active ANC profile not found.")
        audit(conn, auth, environ, "anc_profile_closed", "anc_profile", row["id"], {"status": status})
        return {"ok": True}

    if path == "/api/mch/growth" and method == "POST":
        require_permission(auth, "mch.write")
        patient_id = normalize_patient_id(conn, facility_id, data.get("patient_id"))
        measured = parse_date(data.get("measured_on") or now_local().date().isoformat(), "Measurement date")
        weight = positive_number(data, "weight_kg", "Weight", 0.3, 80)
        height = positive_number(data, "height_cm", "Height", 20, 200)
        muac = positive_number(data, "muac_cm", "MUAC", 5, 40)
        if weight is None and height is None and muac is None: raise HttpError(400, "Enter at least one measurement.")
        conn.execute("INSERT INTO growth_records(facility_id,patient_id,measured_on,weight_kg,height_cm,muac_cm,recorded_by) VALUES(%s,%s,%s,%s,%s,%s,%s)",
                     (facility_id, patient_id, measured, weight, height, muac, auth["user_id"]))
        audit(conn, auth, environ, "growth_recorded", "patient", patient_id)
        return {"ok": True}, 201

    if path == "/api/mch/immunisations" and method == "POST":
        require_permission(auth, "mch.write")
        patient_id = normalize_patient_id(conn, facility_id, data.get("patient_id"))
        code = data.get("vaccine_code")
        if code not in KEPI_CODES: raise HttpError(400, "Select a vaccine from the schedule.")
        given = parse_date(data.get("given_on") or now_local().date().isoformat(), "Date given")
        if given > now_local().date(): raise HttpError(400, "The date given cannot be in the future.")
        conn.execute("""INSERT INTO immunisations(facility_id,patient_id,vaccine_code,given_on,batch,recorded_by) VALUES(%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (facility_id,patient_id,vaccine_code) DO UPDATE SET given_on=EXCLUDED.given_on,batch=EXCLUDED.batch""",
                     (facility_id, patient_id, code, given, optional_text(data, "batch", 60), auth["user_id"]))
        audit(conn, auth, environ, "immunisation_recorded", "patient", patient_id, {"vaccine": code})
        return {"ok": True}, 201

    return None


# ---------- Account security: two-step sign-in, recovery codes and password reset ----------
TOTP_STEP_SECONDS = 30
TOTP_ISSUER = "AFYACORE"
RECOVERY_CODE_COUNT = 10
RECOVERY_ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"
LOGIN_CHALLENGE_MINUTES = 5
LOGIN_CHALLENGE_ATTEMPTS = 5
RESET_TOKEN_MINUTES = 30


def totp_code(secret_b32, step):
    key = base64.b32decode(secret_b32 + "=" * (-len(secret_b32) % 8), casefold=True)
    digest = hmac.new(key, step.to_bytes(8, "big"), hashlib.sha1).digest()
    offset = digest[-1] & 15
    return "%06d" % ((int.from_bytes(digest[offset:offset + 4], "big") & 0x7FFFFFFF) % 1_000_000)


def totp_current_step():
    return int(datetime.now(TZ).timestamp()) // TOTP_STEP_SECONDS


def totp_matching_step(secret_b32, code, last_step=0):
    """Return the time step the code belongs to (allowing one step of clock drift), or None."""
    code = re.sub(r"\s", "", code or "") if isinstance(code, str) else ""
    if not re.fullmatch(r"\d{6}", code):
        return None
    now = totp_current_step()
    for step in (now - 1, now, now + 1):
        if step > last_step and hmac.compare_digest(totp_code(secret_b32, step), code):
            return step
    return None


def totp_secret_name(user_id):
    return "TOTP:" + str(user_id)


def recovery_code_hash(code):
    return hash_token("recovery:" + re.sub(r"[^a-z0-9]", "", code.lower()))


def new_recovery_codes(conn, user_id):
    conn.execute("DELETE FROM mfa_recovery_codes WHERE user_id=%s", (user_id,))
    codes = []
    for _ in range(RECOVERY_CODE_COUNT):
        raw = "".join(secrets.choice(RECOVERY_ALPHABET) for _ in range(10))
        code = raw[:5] + "-" + raw[5:]
        conn.execute("INSERT INTO mfa_recovery_codes(user_id,code_hash) VALUES(%s,%s)", (user_id, recovery_code_hash(code)))
        codes.append(code)
    return codes


def otpauth_qr(uri):
    """An SVG QR code as a data: URI (allowed by the CSP), or "" when segno is not installed."""
    try:
        import segno
    except ImportError:
        return ""
    return segno.make(uri, error="m").svg_data_uri(scale=5, border=2, dark="#062845")


def generate_temporary_password():
    temp = secrets.token_urlsafe(18)
    while not any(ch.isdigit() for ch in temp) or not any(ch.isalpha() for ch in temp):
        temp = secrets.token_urlsafe(18)
    return temp


def require_pre_csrf(environ):
    pre_cookie = load_cookie(environ, PRE_CSRF_COOKIE)
    supplied = environ.get("HTTP_X_CSRF_TOKEN", "")
    if not pre_cookie or not hmac.compare_digest(pre_cookie, supplied):
        raise HttpError(403, "Refresh the sign-in page and try again.")


def throttle(conn, key, limit, minutes=15):
    hashed = hashlib.sha256(key.encode()).hexdigest()
    count = conn.execute("SELECT count(*) AS n FROM login_attempts WHERE attempt_key=%s AND attempted_at>now()-(%s * interval '1 minute')",
                         (hashed, minutes)).fetchone()["n"]
    if count >= limit:
        raise HttpError(429, "Too many attempts. Try again in " + str(minutes) + " minutes.")
    conn.execute("INSERT INTO login_attempts(attempt_key) VALUES(%s)", (hashed,))


def system_audit(conn, facility_id, actor_id, environ, action, entity, entity_id="", metadata=None):
    audit(conn, {"facility_id": facility_id, "user_id": actor_id}, environ, action, entity, entity_id, metadata)


def start_session(conn, user, environ, method="password"):
    raw = secrets.token_urlsafe(48)
    csrf = secrets.token_urlsafe(32)
    conn.execute(
        "INSERT INTO sessions(id_hash,user_id,facility_id,csrf_token,expires_at) VALUES(%s,%s,%s,%s,now()+(%s * interval '1 hour'))",
        (hash_token(raw), user["id"], user["facility_id"], csrf, SESSION_HOURS),
    )
    system_audit(conn, user["facility_id"], user["id"], environ, "login", "session", hash_token(raw)[:12], {"method": method})
    auth = conn.execute(
        """SELECT u.id AS user_id,u.facility_id,u.email,u.full_name,u.role,u.must_change_password,u.totp_enabled_at,
                  f.code AS facility_code,f.name AS facility_name,f.mfa_required
           FROM users u JOIN facilities f ON f.id=u.facility_id WHERE u.id=%s""", (user["id"],)).fetchone()
    headers = [
        ("Set-Cookie", cookie_header(SESSION_COOKIE, raw, SESSION_HOURS * 3600, True)),
        ("Set-Cookie", cookie_header(PRE_CSRF_COOKIE, "", 0, False)),
    ]
    return 200, {"user": session_user(auth), "csrfToken": csrf}, headers


def public_base_url():
    base = env("AFYA_PUBLIC_URL")
    if not base and env("AFYA_PUBLIC_DOMAIN"):
        base = "https://" + env("AFYA_PUBLIC_DOMAIN")
    if not base and env("VERCEL_PROJECT_PRODUCTION_URL"):
        base = "https://" + env("VERCEL_PROJECT_PRODUCTION_URL")
    return base.rstrip("/")


def send_email(to, subject, text):
    """Send a plain-text email. EMAIL_PROVIDER=smtp sends through SMTP_*; anything else is test mode (not sent)."""
    provider = env("EMAIL_PROVIDER", "stub").lower()
    if provider != "smtp":
        LOG.warning("Email to %s not sent: EMAIL_PROVIDER is not smtp (test mode).", to.split("@")[-1])
        return False
    import smtplib
    import ssl
    from email.message import EmailMessage
    message = EmailMessage()
    message["From"] = env("EMAIL_FROM") or env("SMTP_USERNAME")
    message["To"] = to
    message["Subject"] = subject
    message.set_content(text)
    host, port = env("SMTP_HOST"), int(env("SMTP_PORT", "587") or "587")
    context = ssl.create_default_context()
    try:
        if port == 465:
            server = smtplib.SMTP_SSL(host, port, context=context, timeout=15)
        else:
            server = smtplib.SMTP(host, port, timeout=15)
            server.starttls(context=context)
        with server:
            if env("SMTP_USERNAME"):
                server.login(env("SMTP_USERNAME"), env("SMTP_PASSWORD"))
            server.send_message(message)
        return True
    except (OSError, smtplib.SMTPException):
        LOG.exception("Email could not be sent.")
        return False


def public_account_endpoint(conn, environ, method, path, data):
    """Sign-in steps that run before a session exists. Returns None when the path is not one of them."""
    remote = client_ip(environ) or ""
    if path == "/api/login/mfa" and method == "POST":
        require_pre_csrf(environ)
        challenge = data.get("challenge")
        if not isinstance(challenge, str) or not 20 <= len(challenge) <= 120:
            raise HttpError(401, "Your sign-in step expired. Sign in again.")
        row = conn.execute(
            """UPDATE login_challenges SET attempts=attempts+1 WHERE id_hash=%s AND expires_at>now()
               RETURNING user_id,facility_id,attempts""", (hash_token("mfa:" + challenge),)).fetchone()
        if not row or row["attempts"] > LOGIN_CHALLENGE_ATTEMPTS:
            raise HttpError(401, "Your sign-in step expired. Sign in again.")
        user = conn.execute(
            """SELECT u.* FROM users u WHERE u.id=%s AND u.facility_id=%s AND u.is_active AND u.totp_enabled_at IS NOT NULL""",
            (row["user_id"], row["facility_id"])).fetchone()
        if not user:
            raise HttpError(401, "Your sign-in step expired. Sign in again.")
        code = data.get("code") if isinstance(data.get("code"), str) else ""
        used = None
        secret = decrypt_secret(user["facility_id"], totp_secret_name(user["id"]), user["totp_secret"] or "")
        step = totp_matching_step(secret, code, user["totp_last_step"]) if secret else None
        if step is not None and conn.execute(
                "UPDATE users SET totp_last_step=%s WHERE id=%s AND totp_last_step<%s RETURNING 1", (step, user["id"], step)).fetchone():
            used = "totp"
        elif re.fullmatch(r"[A-Za-z0-9]{5}-?[A-Za-z0-9]{5}", code.strip()) and conn.execute(
                "UPDATE mfa_recovery_codes SET used_at=now() WHERE user_id=%s AND code_hash=%s AND used_at IS NULL RETURNING 1",
                (user["id"], recovery_code_hash(code.strip()))).fetchone():
            used = "recovery_code"
        if not used:
            left = LOGIN_CHALLENGE_ATTEMPTS - row["attempts"]
            return 400, {"error": "That code is not correct." + (" " + str(left) + " tries left." if left > 0 else " Sign in again."), "mfaRetry": left > 0}, []
        conn.execute("DELETE FROM login_challenges WHERE id_hash=%s OR expires_at<now()", (hash_token("mfa:" + challenge),))
        return start_session(conn, user, environ, "password+" + used)

    if path == "/api/password/forgot" and method == "POST":
        require_pre_csrf(environ)
        throttle(conn, "forgot-ip|" + remote, 10)
        facility_code = required_text(data, "facility_code", "Facility code", 40).upper()
        email = valid_email(required_text(data, "email", "Email", 254))
        throttle(conn, "forgot|" + facility_code + "|" + email, 3, 60)
        user = conn.execute(
            """SELECT u.id,u.facility_id,u.email,u.full_name,f.name AS facility_name FROM users u JOIN facilities f ON f.id=u.facility_id
               WHERE f.code=%s AND u.email=%s AND u.is_active""", (facility_code, email)).fetchone()
        reply = {"ok": True, "message": "If that account exists, a reset link is on its way. It works for 30 minutes."}
        if not user:
            return reply
        base = public_base_url()
        if not base:
            LOG.error("Password reset requested but AFYA_PUBLIC_URL is not set, so no link can be built.")
            return reply
        raw = secrets.token_urlsafe(32)
        conn.execute("UPDATE password_reset_tokens SET used_at=now() WHERE user_id=%s AND used_at IS NULL", (user["id"],))
        conn.execute("INSERT INTO password_reset_tokens(id_hash,user_id,facility_id,expires_at) VALUES(%s,%s,%s,now()+(%s * interval '1 minute'))",
                     (hash_token("reset:" + raw), user["id"], user["facility_id"], RESET_TOKEN_MINUTES))
        link = base + "/#reset=" + raw
        sent = send_email(user["email"], "Reset your AFYACORE password",
                          "Hello " + user["full_name"] + ",\n\n"
                          "Someone asked to reset the password for your AFYACORE account at " + user["facility_name"] + ".\n\n"
                          "Open this link within 30 minutes to choose a new password:\n" + link + "\n\n"
                          "If you did not ask for this, ignore this email; your password stays the same.\n")
        if env("AFYA_EMAIL_LOG_LINKS").lower() == "true" and not sent:
            LOG.warning("Test mode password reset link: %s", link)
        system_audit(conn, user["facility_id"], user["id"], environ, "password_reset_requested", "user", user["id"], {"email_sent": sent})
        return reply

    if path == "/api/password/reset" and method == "POST":
        require_pre_csrf(environ)
        throttle(conn, "reset-ip|" + remote, 10)
        token = data.get("token")
        if not isinstance(token, str) or not 20 <= len(token) <= 120:
            raise HttpError(400, "This reset link is not valid. Ask for a new one.")
        row = conn.execute(
            """SELECT t.id_hash,t.user_id,t.facility_id FROM password_reset_tokens t JOIN users u ON u.id=t.user_id
               WHERE t.id_hash=%s AND t.used_at IS NULL AND t.expires_at>now() AND u.is_active FOR UPDATE OF t""",
            (hash_token("reset:" + token),)).fetchone()
        if not row:
            raise HttpError(400, "This reset link has expired or was already used. Ask for a new one.")
        new = data.get("new_password")
        validate_password(new)
        conn.execute("UPDATE password_reset_tokens SET used_at=now() WHERE id_hash=%s", (row["id_hash"],))
        conn.execute("UPDATE users SET password_hash=%s,must_change_password=FALSE WHERE id=%s", (password_hash(new), row["user_id"]))
        conn.execute("UPDATE sessions SET revoked_at=now() WHERE user_id=%s AND revoked_at IS NULL", (row["user_id"],))
        system_audit(conn, row["facility_id"], row["user_id"], environ, "password_reset_completed", "user", row["user_id"])
        return {"ok": True}
    return None


def account_security_endpoint(conn, auth, environ, method, path, parts, data):
    """Two-step sign-in and staff account resets. Returns None when the path is not one of them."""
    facility_id = auth["facility_id"]

    if path == "/api/me/security" and method == "GET":
        left = conn.execute("SELECT count(*) AS n FROM mfa_recovery_codes WHERE user_id=%s AND used_at IS NULL", (auth["user_id"],)).fetchone()["n"]
        return {"mfaEnabled": bool(auth["totp_enabled_at"]), "mfaRequired": bool(auth["mfa_required"]),
                "enabledAt": auth["totp_enabled_at"].isoformat() if auth["totp_enabled_at"] else "", "recoveryCodesLeft": left}

    if path == "/api/me/mfa/setup" and method == "POST":
        if auth["must_change_password"]:
            raise HttpError(403, "Change your temporary password before continuing.")
        if auth["totp_enabled_at"]:
            raise HttpError(409, "Two-step sign-in is already on for this account.")
        secret = base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")
        conn.execute("UPDATE users SET totp_pending_secret=%s WHERE id=%s AND facility_id=%s",
                     (encrypt_secret(facility_id, totp_secret_name(auth["user_id"]), secret), auth["user_id"], facility_id))
        label = urllib.parse.quote(TOTP_ISSUER + " (" + auth["facility_code"] + "):" + auth["email"])
        uri = "otpauth://totp/" + label + "?secret=" + secret + "&issuer=" + TOTP_ISSUER + "&algorithm=SHA1&digits=6&period=30"
        return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), "uri": uri, "qr": otpauth_qr(uri)}

    if path == "/api/me/mfa/enable" and method == "POST":
        if auth["must_change_password"]:
            raise HttpError(403, "Change your temporary password before continuing.")
        row = conn.execute("SELECT totp_pending_secret FROM users WHERE id=%s AND facility_id=%s FOR UPDATE", (auth["user_id"], facility_id)).fetchone()
        secret = decrypt_secret(facility_id, totp_secret_name(auth["user_id"]), row["totp_pending_secret"] or "") if row else None
        if not secret:
            raise HttpError(409, "Start the setup again to get a new key.")
        step = totp_matching_step(secret, data.get("code"))
        if step is None:
            raise HttpError(400, "That code is not correct. Check the time on your phone and try the newest code.")
        conn.execute("""UPDATE users SET totp_secret=totp_pending_secret,totp_pending_secret=NULL,totp_enabled_at=now(),totp_last_step=%s
                        WHERE id=%s AND facility_id=%s""", (step, auth["user_id"], facility_id))
        codes = new_recovery_codes(conn, auth["user_id"])
        conn.execute("UPDATE sessions SET revoked_at=now() WHERE user_id=%s AND id_hash<>%s AND revoked_at IS NULL", (auth["user_id"], auth["id_hash"]))
        audit(conn, auth, environ, "mfa_enabled", "user", auth["user_id"])
        return {"ok": True, "recoveryCodes": codes}

    if path in ("/api/me/mfa/disable", "/api/me/mfa/recovery-codes") and method == "POST":
        require_auth(auth)
        if not auth["totp_enabled_at"]:
            raise HttpError(409, "Two-step sign-in is not on for this account.")
        password = data.get("current_password")
        if not isinstance(password, str) or not password_matches(password, auth["password_hash"]):
            raise HttpError(400, "Current password is incorrect.")
        if path.endswith("recovery-codes"):
            codes = new_recovery_codes(conn, auth["user_id"])
            audit(conn, auth, environ, "mfa_recovery_codes_regenerated", "user", auth["user_id"])
            return {"ok": True, "recoveryCodes": codes}
        if auth["mfa_required"]:
            raise HttpError(409, "Your facility requires two-step sign-in, so it cannot be turned off.")
        conn.execute("""UPDATE users SET totp_secret=NULL,totp_pending_secret=NULL,totp_enabled_at=NULL,totp_last_step=0
                        WHERE id=%s AND facility_id=%s""", (auth["user_id"], facility_id))
        conn.execute("DELETE FROM mfa_recovery_codes WHERE user_id=%s", (auth["user_id"],))
        audit(conn, auth, environ, "mfa_disabled", "user", auth["user_id"])
        return {"ok": True}

    if path == "/api/facility/security" and method == "PATCH":
        require_permission(auth, "settings.write")
        required = data.get("mfa_required")
        if not isinstance(required, bool):
            raise HttpError(400, "Say whether two-step sign-in is required.")
        if required and not auth["totp_enabled_at"]:
            raise HttpError(409, "Turn on two-step sign-in for your own account first.")
        conn.execute("UPDATE facilities SET mfa_required=%s WHERE id=%s", (required, facility_id))
        audit(conn, auth, environ, "facility_mfa_policy_changed", "facility", facility_id, {"mfa_required": required})
        return {"ok": True, "mfaRequired": required}

    if len(parts) == 4 and parts[:2] == ["api", "users"] and parts[3] in ("password-reset", "mfa-reset") and method == "POST":
        require_permission(auth, "staff.write")
        row = conn.execute("SELECT id,email,is_active FROM users WHERE facility_id=%s AND id=%s FOR UPDATE", (facility_id, parts[2])).fetchone()
        if not row:
            raise HttpError(404, "Staff account not found.")
        if row["id"] == auth["user_id"]:
            raise HttpError(409, "Use Settings to change your own sign-in details.")
        conn.execute("UPDATE sessions SET revoked_at=now() WHERE user_id=%s AND revoked_at IS NULL", (row["id"],))
        if parts[3] == "password-reset":
            temp = generate_temporary_password()
            conn.execute("UPDATE users SET password_hash=%s,must_change_password=TRUE WHERE id=%s", (password_hash(temp), row["id"]))
            conn.execute("UPDATE password_reset_tokens SET used_at=now() WHERE user_id=%s AND used_at IS NULL", (row["id"],))
            audit(conn, auth, environ, "staff_password_reset", "user", row["id"])
            return {"ok": True, "email": row["email"], "temporary_password": temp}
        conn.execute("""UPDATE users SET totp_secret=NULL,totp_pending_secret=NULL,totp_enabled_at=NULL,totp_last_step=0 WHERE id=%s""", (row["id"],))
        conn.execute("DELETE FROM mfa_recovery_codes WHERE user_id=%s", (row["id"],))
        audit(conn, auth, environ, "staff_mfa_reset", "user", row["id"])
        return {"ok": True, "email": row["email"]}
    return None


def endpoint(conn, auth, environ, method, path, data):
    if not auth:
        raise HttpError(401, "Sign in to continue.")
    facility_id = auth["facility_id"]
    parts = [x for x in path.split("/") if x]

    handled = account_security_endpoint(conn, auth, environ, method, path, parts, data)
    if handled is not None:
        return handled

    handled = kenya_endpoint(conn, auth, environ, method, path, parts, data)
    if handled is not None:
        return handled

    if path == "/api/me/password" and method == "POST":
        if not auth:
            raise HttpError(401, "Sign in to continue.")
        old, new = data.get("current_password"), data.get("new_password")
        if not isinstance(old, str) or not password_matches(old, auth["password_hash"]):
            raise HttpError(400, "Current password is incorrect.")
        validate_password(new)
        conn.execute("UPDATE users SET password_hash=%s,must_change_password=FALSE WHERE id=%s AND facility_id=%s", (password_hash(new), auth["user_id"], facility_id))
        conn.execute("UPDATE sessions SET revoked_at=now() WHERE user_id=%s AND id_hash<>%s AND revoked_at IS NULL", (auth["user_id"], auth["id_hash"]))
        audit(conn, auth, environ, "password_changed", "user", auth["user_id"])
        return {"ok": True}

    if path == "/api/bootstrap" and method == "GET":
        require_auth(auth)
        payload = bootstrap(conn, auth)
        audit(conn, auth, environ, "workspace_data_read", "workspace", "bootstrap", {"sections": payload["permissions"]["routes"]})
        return payload

    if path.startswith("/api/datasets/") and method == "GET":
        require_auth(auth)
        name = path.rsplit("/", 1)[-1]
        query = parse_qs(environ.get("QUERY_STRING", ""))
        try:
            offset = max(0, int(query.get("offset", ["0"])[0]))
            limit = min(100, max(1, int(query.get("limit", ["100"])[0])))
        except (ValueError, TypeError):
            raise HttpError(400, "Invalid pagination parameters.")
        return dataset_page(conn, auth, name, offset, limit)

    if path=="/api/facilities/directory" and method=="GET":
        require_permission(auth,"referrals.read")
        rows=conn.execute("SELECT id,code,name FROM facilities WHERE id<>%s ORDER BY name",(facility_id,)).fetchall()
        return {"facilities":[{"id":str(r["id"]),"code":r["code"],"name":r["name"]} for r in rows]}

    if path=="/api/facilities/partners" and method=="POST":
        require_permission(auth,"facilities.partner.write")
        code=required_text(data,"code","Facility code",40).upper()
        if not re.fullmatch(r"[A-Z0-9-]{3,40}",code): raise HttpError(400,"Use 3–40 letters, numbers, or hyphens for the facility code.")
        name=required_text(data,"name","Facility name",180)
        email=valid_email(required_text(data,"email","Administrator email",254))
        admin_name=required_text(data,"admin_name","Administrator name",180)
        temp_password=secrets.token_urlsafe(18)
        while not any(ch.isdigit() for ch in temp_password): temp_password=secrets.token_urlsafe(18)
        facility=conn.execute("INSERT INTO facilities(code,name) VALUES(%s,%s) RETURNING id,code,name",(code,name)).fetchone()
        admin=conn.execute("""INSERT INTO users(facility_id,email,full_name,role,department,password_hash,must_change_password)
          VALUES(%s,%s,%s,'facility_admin','Administration',%s,TRUE) RETURNING id""",(facility["id"],email,admin_name,password_hash(temp_password))).fetchone()
        audit(conn,auth,environ,"partner_facility_registered","facility",facility["id"],{"code":code,"admin_user":str(admin["id"])})
        return {"facility":{"id":str(facility["id"]),"code":facility["code"],"name":facility["name"]},"admin_email":email,"temporary_password":temp_password},201

    if path=="/api/continuity-mesh" and method=="GET":
        require_permission(auth,"referrals.read")
        return {"handoffs":continuity_mesh(conn,auth)}

    if len(parts)==4 and parts[:2]==["api","continuity-mesh"] and parts[3]=="status" and method=="PATCH":
        require_permission(auth,"referrals.write")
        status=data.get("status")
        handoff=conn.execute("SELECT id,origin_facility_id,referral_id,status FROM care_handoffs WHERE id=%s AND destination_facility_id=%s FOR UPDATE",(parts[2],facility_id)).fetchone()
        if not handoff: raise HttpError(404,"Incoming care hand-off not found.")
        allowed={"Sent":{"Acknowledged","Cancelled"},"Acknowledged":{"Completed","Cancelled"}}
        if status not in allowed.get(handoff["status"],set()): raise HttpError(409,"That hand-off transition is not allowed.")
        if status=="Acknowledged":
            conn.execute("UPDATE care_handoffs SET status=%s,acknowledged_at=now(),acknowledged_by=%s WHERE id=%s",(status,auth["user_id"],handoff["id"]))
        elif status=="Completed":
            conn.execute("UPDATE care_handoffs SET status=%s,completed_at=now(),completed_by=%s WHERE id=%s",(status,auth["user_id"],handoff["id"]))
        else:
            conn.execute("UPDATE care_handoffs SET status=%s WHERE id=%s",(status,handoff["id"]))
        stamp={"Acknowledged":"acknowledged_at","Completed":"completed_at"}.get(status)
        conn.execute("UPDATE referrals SET status=%s"+(f",{stamp}=now()" if stamp else "")+" WHERE facility_id=%s AND id=%s",(status,handoff["origin_facility_id"],handoff["referral_id"]))
        audit(conn,auth,environ,"care_handoff_status_changed","care_handoff",handoff["id"],{"status":status,"source_facility":str(handoff["origin_facility_id"])})
        return {"ok":True,"status":status}

    if len(parts)==4 and parts[:2]==["api","patients"] and parts[3]=="passport" and method=="GET":
        require_permission(auth,"patient.share")
        patient_id=normalize_patient_id(conn,facility_id,parts[2])
        if not consent_current(latest_sharing_consent(conn,facility_id,patient_id,"care_passport")):
            raise HttpError(403,"A current patient sharing consent is required before exporting this care passport.")
        bundle=patient_passport(conn,facility_id,patient_id,auth["facility_name"])
        audit(conn,auth,environ,"care_passport_exported","patient",patient_id,{"format":"FHIR R4 collection"})
        return bundle,200,[("Content-Disposition","attachment; filename=afycore-care-passport.json")]

    if len(parts)==4 and parts[:2]==["api","patients"] and parts[3]=="sharing-consent" and method=="POST":
        require_permission(auth,"patient.share")
        patient_id=normalize_patient_id(conn,facility_id,parts[2])
        granted=data.get("granted")
        if not isinstance(granted,bool): raise HttpError(400,"Specify whether consent is granted or revoked.")
        purpose=data.get("purpose","care_passport")
        if purpose not in ("care_passport","referral"): raise HttpError(400,"Select a valid sharing purpose.")
        consent_method=required_text(data,"method","Consent method",30) if granted else ""
        if granted and consent_method not in ("Written","Verbal","Guardian"):
            raise HttpError(400,"Select Written, Verbal, or Guardian consent.")
        evidence=required_text(data,"evidence_reference","Consent record reference",120) if granted else optional_text(data,"evidence_reference",120)
        days=data.get("expires_in_days",30)
        try: days=int(days)
        except (TypeError,ValueError): raise HttpError(400,"Consent duration must be in days.")
        if granted and not 1<=days<=365: raise HttpError(400,"Consent must expire within 1–365 days.")
        conn.execute("INSERT INTO patient_sharing_consents(facility_id,patient_id,purpose,granted,consent_method,evidence_reference,expires_at,recorded_by) VALUES(%s,%s,%s,%s,%s,%s,CASE WHEN %s THEN now()+(%s * interval '1 day') ELSE now() END,%s)",
                     (facility_id,patient_id,purpose,granted,consent_method,evidence,granted,days,auth["user_id"]))
        audit(conn,auth,environ,"sharing_consent_recorded","patient",patient_id,{"purpose":purpose,"granted":granted,"method":consent_method})
        return {"ok":True,"granted":granted,"expires_in_days":days if granted else 0}

    if path=="/api/quality" and method=="GET":
        require_permission(auth,"reports.read")
        row=conn.execute("""SELECT
          (SELECT count(*) FROM appointments WHERE facility_id=%s AND scheduled_at>=now()-interval '30 days') AS appts,
          (SELECT count(*) FROM appointments WHERE facility_id=%s AND scheduled_at>=now()-interval '30 days' AND status IN ('No-show','No show')) AS no_shows,
          (SELECT count(*) FROM lab_requests WHERE facility_id=%s AND status='Validated' AND reviewed_at IS NULL) AS unreviewed_labs,
          (SELECT count(*) FROM care_enrollments WHERE facility_id=%s AND status='Active' AND next_due<current_date) AS overdue_gaps,
          (SELECT count(*) FROM medicines WHERE facility_id=%s AND stock<=reorder_level) AS low_stock,
          (SELECT count(*) FROM patient_messages WHERE facility_id=%s AND status='Queued') AS queued_messages,
          (SELECT round(avg(extract(epoch FROM (validated_at-requested_at))/3600)::numeric,1) FROM lab_requests WHERE facility_id=%s AND validated_at IS NOT NULL AND requested_at>=now()-interval '30 days') AS lab_hours""",
          (facility_id,facility_id,facility_id,facility_id,facility_id,facility_id,facility_id)).fetchone()
        return {"periodDays":30,"appointments":row["appts"],"noShows":row["no_shows"],"noShowRate":round(row["no_shows"]*100/row["appts"],1) if row["appts"] else 0,
                "unreviewedLabs":row["unreviewed_labs"],"overdueCareGaps":row["overdue_gaps"],"lowStock":row["low_stock"],"queuedMessages":row["queued_messages"],"averageLabHours":float(row["lab_hours"] or 0)}

    if path=="/api/care" and method=="POST":
        require_permission(auth,"continuity.write")
        patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id")); program=data.get("program_key")
        if program not in ("maternal","hypertension","diabetes","preventive","other"): raise HttpError(400,"Select a valid follow-up programme.")
        due=parse_date(data.get("next_due"),"Next due date")
        row=conn.execute("""INSERT INTO care_enrollments(facility_id,patient_id,program_key,label,next_due,notes,created_by)
          VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id""",(facility_id,patient_id,program,required_text(data,"label","Care-gap action",180),due,optional_text(data,"notes",1000),auth["user_id"])).fetchone()
        audit(conn,auth,environ,"care_gap_created","care_enrollment",row["id"],{"program":program,"next_due":due.isoformat()})
        return {"ok":True,"id":str(row["id"])},201

    if len(parts)==4 and parts[:2]==["api","care"] and parts[3]=="status" and method=="PATCH":
        require_permission(auth,"continuity.write"); status=data.get("status")
        if status not in ("Active","Completed","Paused","Cancelled"): raise HttpError(400,"Choose a valid follow-up status.")
        row=conn.execute("UPDATE care_enrollments SET status=%s,completed_at=CASE WHEN %s='Completed' THEN now() ELSE NULL END WHERE facility_id=%s AND id=%s RETURNING patient_id",(status,status,facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Care follow-up not found.")
        audit(conn,auth,environ,"care_gap_status_changed","care_enrollment",parts[2],{"status":status}); return {"ok":True}

    if path=="/api/referrals" and method=="POST":
        require_permission(auth,"referrals.write"); patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        priority=data.get("priority","Routine")
        if priority not in ("Routine","Urgent"): raise HttpError(400,"Select a valid referral priority.")
        destination_id=None
        if data.get("destination_facility_id"):
            try: destination_id=uuid.UUID(data["destination_facility_id"])
            except (ValueError,TypeError,AttributeError): raise HttpError(400,"Select a valid receiving facility.")
            dest=conn.execute("SELECT id,name FROM facilities WHERE id=%s AND id<>%s",(destination_id,facility_id)).fetchone()
            if not dest: raise HttpError(400,"Choose a different, registered receiving facility.")
            destination=dest["name"]
        else: destination=required_text(data,"destination","Destination",180)
        row=conn.execute("INSERT INTO referrals(facility_id,patient_id,destination,destination_facility_id,reason,priority,created_by) VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id",(facility_id,patient_id,destination,destination_id,required_text(data,"reason","Referral reason",2000),priority,auth["user_id"])).fetchone()
        audit(conn,auth,environ,"referral_created","referral",row["id"],{"patient_id":str(patient_id),"connected_facility":bool(destination_id)}); return {"ok":True,"id":str(row["id"])},201

    if len(parts)==4 and parts[:2]==["api","referrals"] and parts[3]=="status" and method=="PATCH":
        require_permission(auth,"referrals.write"); status=data.get("status")
        row=conn.execute("SELECT id,patient_id,status,destination_facility_id FROM referrals WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Referral not found.")
        allowed={"Draft":{"Sent","Cancelled"},"Sent":{"Acknowledged","Completed","Cancelled"},"Acknowledged":{"Completed","Cancelled"}}
        if status not in allowed.get(row["status"],set()): raise HttpError(409,"That referral transition is not allowed.")
        if row["destination_facility_id"] and status in ("Acknowledged","Completed"):
            raise HttpError(409,"The receiving facility must acknowledge and complete this hand-off in Continuity Mesh.")
        if status=="Sent" and not consent_current(latest_sharing_consent(conn,facility_id,row["patient_id"],"referral")):
            raise HttpError(403,"Record current referral sharing consent before sending.")
        stamp={"Sent":"sent_at","Acknowledged":"acknowledged_at","Completed":"completed_at"}.get(status)
        conn.execute("UPDATE referrals SET status=%s"+(f",{stamp}=now()" if stamp else "")+" WHERE facility_id=%s AND id=%s",(status,facility_id,row["id"]))
        handoff_id=None
        if status=="Sent" and row["destination_facility_id"]:
            summary=patient_passport(conn,facility_id,row["patient_id"],auth["facility_name"])
            h=conn.execute("""INSERT INTO care_handoffs(origin_facility_id,destination_facility_id,referral_id,patient_id,summary)
              VALUES(%s,%s,%s,%s,%s::jsonb) RETURNING id""",(facility_id,row["destination_facility_id"],row["id"],row["patient_id"],json.dumps(summary))).fetchone()
            handoff_id=str(h["id"])
        audit(conn,auth,environ,"referral_status_changed","referral",row["id"],{"from":row["status"],"to":status,"handoff_id":handoff_id}); return {"ok":True,"handoff_id":handoff_id}

    if path=="/api/communications" and method=="POST":
        require_permission(auth,"communications.write"); patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        patient_row=conn.execute("SELECT phone,communication_consent FROM patients WHERE facility_id=%s AND id=%s",(facility_id,patient_id)).fetchone()
        if not patient_row or not patient_row["phone"]: raise HttpError(409,"Add a verified phone number before queuing a reminder.")
        if not patient_row["communication_consent"]: raise HttpError(403,"Record patient communication consent before queuing a reminder.")
        channel=data.get("channel","SMS")
        if channel not in ("SMS","WhatsApp"): raise HttpError(400,"Select SMS or WhatsApp.")
        row=conn.execute("INSERT INTO patient_messages(facility_id,patient_id,channel,destination,message,consent_at_creation,created_by) VALUES(%s,%s,%s,%s,%s,TRUE,%s) RETURNING id",(facility_id,patient_id,channel,patient_row["phone"],required_text(data,"message","Reminder text",500),auth["user_id"])).fetchone()
        audit(conn,auth,environ,"patient_message_queued","patient_message",row["id"],{"channel":channel,"provider":"not_configured"}); return {"ok":True,"id":str(row["id"]),"status":"Queued"},201

    if path == "/api/patients" and method == "POST":
        require_permission(auth, "patients.create")
        first = required_text(data, "first_name", "First name", 100)
        last = required_text(data, "last_name", "Last name", 100)
        sex = required_text(data, "sex", "Sex", 40)
        if sex not in ("Female","Male","Prefer not to say"):
            raise HttpError(400, "Select a valid sex value.")
        dob = parse_date(data["date_of_birth"], "Date of birth") if data.get("date_of_birth") else None
        email = optional_text(data, "email", 254).lower()
        if email and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            raise HttpError(400, "Enter a valid email address.")
        sha_member = optional_text(data, "sha_member_number", 40).upper()
        if sha_member and not re.fullmatch(r"[A-Z0-9-]{4,40}", sha_member):
            raise HttpError(400, "Enter a valid SHA member number (letters, numbers and hyphens).")
        number = conn.execute("UPDATE facilities SET next_patient_number=next_patient_number+1 WHERE id=%s RETURNING next_patient_number-1 AS n", (facility_id,)).fetchone()["n"]
        patient_number = "AF-" + str(number)
        row = conn.execute(
            """INSERT INTO patients(facility_id,patient_number,first_name,last_name,sex,date_of_birth,phone,email,blood_group,allergies,next_of_kin,consent_status,communication_consent,sha_member_number,sha_eligibility,sha_checked_at,created_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,CASE WHEN %s<>'' THEN now() END,%s)
               RETURNING id,patient_number,first_name,last_name,sex,date_of_birth,phone,email,blood_group,allergies,next_of_kin,consent_status,communication_consent,sha_member_number,sha_eligibility,created_at""",
            (facility_id,patient_number,first,last,sex,dob,optional_text(data,"phone",40),email,optional_text(data,"blood_group",8),optional_text(data,"allergies",1200),optional_text(data,"next_of_kin",240),data.get("consent_status","Not recorded"),bool(data.get("communication_consent",False)),sha_member,sha_eligibility_check(sha_member),sha_member,auth["user_id"]),
        ).fetchone()
        audit(conn,auth,environ,"patient_created","patient",row["id"],{"patient_number":patient_number})
        return {"patient":map_patient(row,True)}, 201

    if path == "/api/appointments" and method == "POST":
        require_permission(auth,"appointments.write")
        patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        day=parse_date(data.get("date"),"Appointment date")
        try:
            hm=time.fromisoformat(required_text(data,"time","Appointment time",5))
        except ValueError:
            raise HttpError(400,"Enter a valid appointment time.")
        scheduled=datetime.combine(day,hm,TZ)
        clinician=required_text(data,"clinician","Clinician",120)
        visit_type=required_text(data,"visit_type","Visit type",80)
        row=conn.execute(
            """INSERT INTO appointments(facility_id,patient_id,scheduled_at,clinician,visit_type,note,reminder_requested,created_by)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s)
               RETURNING id,patient_id,scheduled_at,clinician,visit_type,status,note,reminder_requested,checked_in_at""",
            (facility_id,patient_id,scheduled,clinician,visit_type,optional_text(data,"note",500),bool(data.get("reminder_requested")),auth["user_id"]),
        ).fetchone()
        audit(conn,auth,environ,"appointment_created","appointment",row["id"])
        return {"appointment":map_appointment(row)},201

    if len(parts)==4 and parts[:2]==["api","appointments"] and parts[3]=="status" and method=="PATCH":
        require_permission(auth,"appointments.write")
        row=conn.execute("SELECT id,status FROM appointments WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Appointment not found.")
        transitions={"Scheduled":{"Checked in","Cancelled","No-show"},"Checked in":{"Completed","Cancelled"}}
        new=required_text(data,"status","Status",30)
        if new not in transitions.get(row["status"],set()): raise HttpError(409,"That appointment status change is not allowed.")
        queue=None
        if new=="Checked in":
            triage=data.get("triage_level") or "Routine"
            if triage not in TRIAGE_LEVELS: raise HttpError(400,"Select Emergency, Urgent or Routine triage.")
            if triage!="Routine" and auth["role"] not in ACCESS["triage.write"]: raise HttpError(403,"Your account cannot set triage levels.")
            queue,queue_day=assign_queue_number(conn,facility_id)
            conn.execute("UPDATE appointments SET status=%s,checked_in_at=now(),triage_level=%s,queue_number=%s,queue_date=%s WHERE facility_id=%s AND id=%s",(new,triage,queue,queue_day,facility_id,row["id"]))
        else:
            conn.execute("UPDATE appointments SET status=%s WHERE facility_id=%s AND id=%s",(new,facility_id,row["id"]))
        audit(conn,auth,environ,"appointment_status_changed","appointment",row["id"],{"from":row["status"],"to":new,"queue_number":queue})
        return {"ok":True,"queueNumber":queue}

    if path=="/api/waitlist" and method=="POST":
        require_permission(auth,"appointments.waitlist")
        patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        preferred=parse_date(data["preferred_date"],"Preferred date") if data.get("preferred_date") else None
        row=conn.execute("""INSERT INTO appointment_waitlist(facility_id,patient_id,preferred_date,visit_type,note,created_by)
            VALUES(%s,%s,%s,%s,%s,%s) RETURNING id,patient_id,preferred_date,visit_type,note,status,created_at""",
            (facility_id,patient_id,preferred,required_text(data,"visit_type","Visit type",80),optional_text(data,"note",500),auth["user_id"])).fetchone()
        audit(conn,auth,environ,"appointment_waitlisted","appointment_waitlist",row["id"])
        return {"waitlist": {"id":str(row["id"]),"patientId":str(row["patient_id"]),"preferred_date":row["preferred_date"].isoformat() if row["preferred_date"] else "","type":row["visit_type"],"note":row["note"],"status":row["status"],"created":row["created_at"].astimezone(TZ).date().isoformat()}},201

    if len(parts)==4 and parts[:2]==["api","waitlist"] and parts[3]=="status" and method=="PATCH":
        require_permission(auth,"appointments.waitlist")
        status=required_text(data,"status","Status",20)
        if status not in ("Scheduled","Cancelled"): raise HttpError(400,"Select a valid waitlist status.")
        row=conn.execute("UPDATE appointment_waitlist SET status=%s WHERE facility_id=%s AND id=%s AND status='Waiting' RETURNING id",(status,facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Waiting list entry not found.")
        audit(conn,auth,environ,"waitlist_status_changed","appointment_waitlist",row["id"],{"status":status})
        return {"ok":True}

    if path=="/api/encounters" and method=="POST":
        require_permission(auth,"clinical.write")
        patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        day=parse_date(data.get("date") or now_local().date().isoformat(),"Encounter date")
        vitals=parse_vitals(data)
        vitals_text=optional_text(data,"vitals",400) or vitals_summary(vitals)
        soap={k:optional_text(data,k,3000) for k in ("subjective","objective","assessment","plan")}
        notes=optional_text(data,"notes",4000)
        if not notes and not any(soap.values()):
            raise HttpError(400,"Enter a clinical note or at least one SOAP section.")
        row=conn.execute(
            """INSERT INTO encounters(facility_id,patient_id,encounter_at,clinician,diagnosis,notes,vitals,follow_up,subjective,objective,assessment,plan,created_by,""" + VITAL_COLUMNS + """)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,""" + ",".join(["%s"]*len(VITAL_FIELDS)) + """)
               RETURNING id,patient_id,encounter_at,clinician,diagnosis,notes,vitals,follow_up,subjective,objective,assessment,plan,""" + VITAL_COLUMNS,
            (facility_id,patient_id,datetime.combine(day,now_local().time().replace(tzinfo=None),TZ),required_text(data,"clinician","Clinician",120),required_text(data,"diagnosis","Diagnosis",240),notes,vitals_text,optional_text(data,"follow_up",500),soap["subjective"],soap["objective"],soap["assessment"],soap["plan"],auth["user_id"],*[vitals[k] for k in VITAL_FIELDS]),
        ).fetchone()
        audit(conn,auth,environ,"encounter_created","encounter",row["id"],{"patient_id":str(patient_id)})
        return {"encounter":map_encounter(row)},201

    if path=="/api/invoices" and method=="POST":
        require_permission(auth,"billing.write")
        patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        try: amount=int(data.get("amount"))
        except (ValueError,TypeError): raise HttpError(400,"Enter an amount in whole Kenyan shillings.")
        if amount<1 or amount>100_000_000: raise HttpError(400,"Amount must be between KES 1 and KES 100,000,000.")
        status=data.get("status","Pending")
        if status not in ("Pending","Paid"): raise HttpError(400,"Select a valid invoice status.")
        method=required_text(data,"method","Payment method",40) if status=="Paid" else ""
        row=conn.execute(
            """INSERT INTO invoices(facility_id,patient_id,description,amount_kes,status,method,paid_at,created_by)
               VALUES(%s,%s,%s,%s,%s,%s,CASE WHEN %s='Paid' THEN now() ELSE NULL END,%s)
               RETURNING id,patient_id,created_at,description,amount_kes,status,method""",
            (facility_id,patient_id,required_text(data,"description","Description",240),amount,status,method,status,auth["user_id"]),
        ).fetchone()
        audit(conn,auth,environ,"invoice_created","invoice",row["id"],{"amount_kes":amount})
        return {"invoice":map_invoice(row)},201

    if len(parts)==4 and parts[:2]==["api","invoices"] and parts[3]=="receipt" and method=="GET":
        require_permission(auth,"billing.read")
        inv=conn.execute(
            """SELECT i.id,i.description,i.amount_kes,i.amount_paid_kes,i.status,i.method,i.paid_at,i.created_at,
                      p.patient_number,p.first_name,p.last_name
               FROM invoices i JOIN patients p ON p.id=i.patient_id AND p.facility_id=i.facility_id
               WHERE i.facility_id=%s AND i.id=%s""",(facility_id,parts[2])).fetchone()
        if not inv: raise HttpError(404,"Invoice not found.")
        mpesa=conn.execute(
            """SELECT mpesa_receipt,amount_paid_kes,completed_at FROM mpesa_payments
               WHERE facility_id=%s AND invoice_id=%s AND status='Paid' ORDER BY completed_at""",(facility_id,inv["id"])).fetchall()
        total=int(inv["amount_kes"])
        paid=total if inv["status"]=="Paid" else int(inv["amount_paid_kes"] or 0)
        if paid<=0: raise HttpError(409,"A receipt can be printed once a payment is recorded.")
        audit(conn,auth,environ,"receipt_printed","invoice",inv["id"])
        return {"receiptNumber":"RCT-"+str(inv["id"]).replace("-","")[:10].upper(),
                "facility":{"name":auth["facility_name"],"code":auth["facility_code"]},
                "patient":{"number":inv["patient_number"],"name":(inv["first_name"]+" "+inv["last_name"]).strip()},
                "description":inv["description"],"amount":total,"paid":paid,"balance":max(0,total-paid),
                "status":inv["status"],"method":inv["method"] or ("M-Pesa" if mpesa else ""),
                "invoiceDate":inv["created_at"].astimezone(TZ).isoformat(),
                "paidAt":(inv["paid_at"] or (mpesa[-1]["completed_at"] if mpesa else None) or now_local()).astimezone(TZ).isoformat(),
                "mpesaReceipts":[m["mpesa_receipt"] for m in mpesa if m["mpesa_receipt"]],
                "issuedBy":auth["full_name"],"printedAt":now_local().isoformat()}

    if len(parts)==4 and parts[:2]==["api","invoices"] and parts[3]=="payment" and method=="POST":
        require_permission(auth,"billing.write")
        row=conn.execute("SELECT id,status FROM invoices WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Invoice not found.")
        if row["status"]!="Pending": raise HttpError(409,"Only pending invoices can be paid.")
        method=required_text(data,"method","Payment method",40)
        conn.execute("UPDATE invoices SET status='Paid',method=%s,paid_at=now() WHERE facility_id=%s AND id=%s",(method,facility_id,row["id"]))
        audit(conn,auth,environ,"invoice_paid","invoice",row["id"],{"method":method})
        return {"ok":True}

    if path=="/api/medicines" and method=="POST":
        require_permission(auth,"pharmacy.write")
        name=required_text(data,"name","Medicine name",180)
        category=optional_text(data,"category",80)
        unit=required_text(data,"unit","Unit",40)
        try: stock=int(data.get("stock",0)); reorder=int(data.get("reorder",0))
        except (TypeError,ValueError): raise HttpError(400,"Stock quantities must be whole numbers.")
        if stock<0 or reorder<0 or stock>10_000_000: raise HttpError(400,"Stock quantities are outside the allowed range.")
        expiry=parse_date(data["expiry"],"Expiry date") if data.get("expiry") else None
        row=conn.execute(
            """INSERT INTO medicines(facility_id,name,category,stock,reorder_level,unit,expiry)
               VALUES(%s,%s,%s,%s,%s,%s,%s) RETURNING id,name,category,stock,reorder_level,unit,expiry""",
            (facility_id,name,category,stock,reorder,unit,expiry),
        ).fetchone()
        if stock:
            conn.execute("UPDATE medicines SET stock=0 WHERE id=%s",(row["id"],))
            receive_batch(conn,facility_id,row["id"],optional_text(data,"batch_number",60).upper() or "OPENING",expiry,stock,0,auth["user_id"],"Initial stock")
            row=conn.execute("SELECT id,name,category,stock,reorder_level,unit,expiry FROM medicines WHERE id=%s",(row["id"],)).fetchone()
        audit(conn,auth,environ,"medicine_created","medicine",row["id"])
        return {"medicine":map_medicine(row)},201

    if len(parts)==4 and parts[:2]==["api","medicines"] and parts[3] in ("dispense","adjust") and method=="POST":
        if parts[3]=="dispense":
            raise HttpError(409,"Stock can only be dispensed against a valid prescription.")
        require_permission(auth,"pharmacy.adjust")
        medicine=conn.execute("SELECT id,stock FROM medicines WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,parts[2])).fetchone()
        if not medicine: raise HttpError(404,"Medicine not found.")
        try: quantity=int(data.get("quantity",1))
        except (ValueError,TypeError): raise HttpError(400,"Quantity must be a whole number.")
        if quantity<1 or quantity>1_000_000: raise HttpError(400,"Quantity is outside the allowed range.")
        direction=data.get("direction")
        if direction not in ("add","remove"): raise HttpError(400,"Select add or remove stock.")
        delta=quantity if direction=="add" else -quantity
        reason=required_text(data,"reason","Adjustment reason",120)
        if direction=="add":
            batch_number=optional_text(data,"batch_number",60).upper() or "UNSPECIFIED"
            expiry=parse_date(data["expiry"],"Expiry date") if data.get("expiry") else None
            receive_batch(conn,facility_id,medicine["id"],batch_number,expiry,quantity,0,auth["user_id"],reason)
        elif data.get("batch_id"):
            batch=conn.execute("SELECT id,quantity FROM medicine_batches WHERE facility_id=%s AND medicine_id=%s AND id=%s FOR UPDATE",(facility_id,medicine["id"],data["batch_id"])).fetchone()
            if not batch: raise HttpError(404,"Batch not found.")
            if batch["quantity"]<quantity: raise HttpError(409,"That batch does not hold enough stock for this movement.")
            conn.execute("UPDATE medicine_batches SET quantity=quantity-%s WHERE id=%s",(quantity,batch["id"]))
            conn.execute("INSERT INTO stock_movements(facility_id,medicine_id,quantity_delta,reason,created_by,batch_id) VALUES(%s,%s,%s,%s,%s,%s)",(facility_id,medicine["id"],-quantity,reason,auth["user_id"],batch["id"]))
            sync_medicine_stock(conn,facility_id,medicine["id"])
        else:
            if medicine["stock"]<quantity: raise HttpError(409,"There is not enough stock for that movement.")
            batches=conn.execute("SELECT id,quantity FROM medicine_batches WHERE facility_id=%s AND medicine_id=%s AND quantity>0 ORDER BY expiry NULLS LAST,received_at FOR UPDATE",(facility_id,medicine["id"])).fetchall()
            remaining=quantity
            for batch in batches:
                if remaining<=0: break
                take=min(remaining,batch["quantity"])
                conn.execute("UPDATE medicine_batches SET quantity=quantity-%s WHERE id=%s",(take,batch["id"]))
                conn.execute("INSERT INTO stock_movements(facility_id,medicine_id,quantity_delta,reason,created_by,batch_id) VALUES(%s,%s,%s,%s,%s,%s)",(facility_id,medicine["id"],-take,reason,auth["user_id"],batch["id"]))
                remaining-=take
            if remaining>0: raise HttpError(409,"There is not enough batch stock for that movement.")
            sync_medicine_stock(conn,facility_id,medicine["id"])
        audit(conn,auth,environ,"stock_moved","medicine",medicine["id"],{"quantity_delta":delta,"reason":reason})
        return {"ok":True}

    if path=="/api/prescriptions" and method=="POST":
        require_permission(auth,"prescriptions.create")
        patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        try:
            medicine_id=uuid.UUID(data.get("medicine_id"))
            quantity=int(data.get("quantity"))
        except (ValueError,TypeError,AttributeError):
            raise HttpError(400,"Select a valid medicine and quantity.")
        medicine=conn.execute("SELECT id FROM medicines WHERE facility_id=%s AND id=%s",(facility_id,medicine_id)).fetchone()
        if not medicine: raise HttpError(404,"Medicine not found in this facility.")
        if quantity<1 or quantity>100_000: raise HttpError(400,"Quantity is outside the allowed range.")
        patient_row=conn.execute("SELECT allergies FROM patients WHERE facility_id=%s AND id=%s",(facility_id,patient_id)).fetchone()
        warning="Recorded allergy information requires pharmacist safety review." if patient_row and patient_row["allergies"].strip().lower() not in NO_ALLERGY_TEXT else ""
        duplicate=conn.execute("SELECT 1 FROM prescriptions WHERE facility_id=%s AND patient_id=%s AND medicine_id=%s AND status='Ordered' LIMIT 1",(facility_id,patient_id,medicine_id)).fetchone()
        if duplicate: raise HttpError(409,"This patient already has an active order for this medicine.")
        row=conn.execute(
            """INSERT INTO prescriptions(facility_id,patient_id,medicine_id,quantity,dosage,frequency,duration,prescriber,created_by,safety_warning)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
               RETURNING id,patient_id,medicine_id,quantity,dosage,frequency,duration,prescriber,status,created_at,safety_warning,safety_reviewed_at""",
            (facility_id,patient_id,medicine_id,quantity,required_text(data,"dosage","Dosage",180),required_text(data,"frequency","Frequency",120),required_text(data,"duration","Duration",120),auth["full_name"],auth["user_id"],warning),
        ).fetchone()
        row["medicine_name"]=conn.execute("SELECT name FROM medicines WHERE facility_id=%s AND id=%s",(facility_id,medicine_id)).fetchone()["name"]
        audit(conn,auth,environ,"prescription_created","prescription",row["id"],{"patient_id":str(patient_id),"medicine_id":str(medicine_id)})
        return {"prescription":map_prescription(row)},201

    if len(parts)==4 and parts[:2]==["api","prescriptions"] and parts[3]=="dispense" and method=="POST":
        require_permission(auth,"prescriptions.dispense")
        prescription=conn.execute(
            """SELECT id,patient_id,medicine_id,quantity,status,safety_warning,safety_reviewed_at
               FROM prescriptions WHERE facility_id=%s AND id=%s FOR UPDATE""",
            (facility_id,parts[2]),
        ).fetchone()
        if not prescription: raise HttpError(404,"Prescription not found.")
        if prescription["status"]!="Ordered": raise HttpError(409,"Only an ordered prescription can be dispensed.")
        if prescription["safety_warning"] and not prescription["safety_reviewed_at"]: raise HttpError(409,"Pharmacist safety review is required before dispensing this order.")
        medicine=conn.execute("SELECT id,stock FROM medicines WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,prescription["medicine_id"])).fetchone()
        if not medicine: raise HttpError(404,"Medicine not found.")
        used=fefo_take(conn,facility_id,medicine["id"],prescription["quantity"],"Prescription dispense",auth["user_id"])
        conn.execute("UPDATE prescriptions SET status='Dispensed',dispensed_by=%s,dispensed_at=now() WHERE facility_id=%s AND id=%s",(auth["user_id"],facility_id,prescription["id"]))
        audit(conn,auth,environ,"prescription_dispensed","prescription",prescription["id"],{"quantity":prescription["quantity"],"batches":used})
        return {"ok":True,"batches":used}

    if len(parts)==4 and parts[:2]==["api","prescriptions"] and parts[3]=="safety-review" and method=="PATCH":
        require_permission(auth,"prescriptions.safety_review")
        note=required_text(data,"note","Safety review note",1000)
        row=conn.execute("UPDATE prescriptions SET safety_reviewed_by=%s,safety_reviewed_at=now(),safety_review_note=%s WHERE facility_id=%s AND id=%s AND status='Ordered' RETURNING id",(auth["user_id"],note,facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Active prescription not found.")
        audit(conn,auth,environ,"prescription_safety_reviewed","prescription",row["id"]); return {"ok":True}

    if path=="/api/labs" and method=="POST":
        require_permission(auth,"labs.request")
        patient_id=normalize_patient_id(conn,facility_id,data.get("patient_id"))
        priority=data.get("priority","Routine")
        if priority not in ("Routine","Urgent"): raise HttpError(400,"Select a valid priority.")
        row=conn.execute(
            """INSERT INTO lab_requests(facility_id,patient_id,test_name,priority,status,created_by)
               VALUES(%s,%s,%s,%s,'Pending',%s)
               RETURNING id,patient_id,test_name,priority,status,result,requested_at,validated_at,reviewed_at,review_note""",
            (facility_id,patient_id,required_text(data,"test","Test",180),priority,auth["user_id"]),
        ).fetchone()
        audit(conn,auth,environ,"lab_request_created","lab_request",row["id"],{"patient_id":str(patient_id)})
        return {"lab":map_lab(row)},201

    if len(parts)==4 and parts[:2]==["api","labs"] and parts[3]=="result" and method=="PATCH":
        require_permission(auth,"labs.result")
        result=required_text(data,"result","Result",4000)
        status=data.get("status","Validated")
        if status not in ("Processing","Validated"): raise HttpError(400,"Select a valid result status.")
        row=conn.execute("SELECT id,status FROM lab_requests WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Laboratory request not found.")
        if row["status"]=="Cancelled": raise HttpError(409,"Cancelled requests cannot receive results.")
        conn.execute("UPDATE lab_requests SET result=%s,status=%s,validated_by=%s,validated_at=CASE WHEN %s='Validated' THEN now() ELSE NULL END,reviewed_by=NULL,reviewed_at=NULL,review_note='' WHERE facility_id=%s AND id=%s",(result,status,auth["user_id"],status,facility_id,row["id"]))
        audit(conn,auth,environ,"lab_result_saved","lab_request",row["id"],{"status":status})
        return {"ok":True}

    if len(parts)==4 and parts[:2]==["api","labs"] and parts[3]=="review" and method in ("POST","PATCH"):
        # POST (one-click from the results inbox) and PATCH (with an optional review note) are both accepted.
        require_permission(auth,"labs.review")
        note=optional_text(data,"note",1000)
        row=conn.execute("SELECT id,status,reviewed_at FROM lab_requests WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Laboratory request not found.")
        if row["status"]!="Validated": raise HttpError(409,"Only validated results can be marked as reviewed.")
        if row["reviewed_at"]: return {"ok":True}
        conn.execute("UPDATE lab_requests SET reviewed_by=%s,reviewed_at=now(),review_note=%s WHERE facility_id=%s AND id=%s",(auth["user_id"],note,facility_id,row["id"]))
        audit(conn,auth,environ,"lab_result_reviewed","lab_request",row["id"])
        return {"ok":True}

    if path=="/api/search/patients" and method=="GET":
        require_permission(auth,"patients.read")
        q=(parse_qs(environ.get("QUERY_STRING","")).get("q",[""])[0]).strip()
        if len(q)<2: return {"items":[]}
        if len(q)>80: raise HttpError(400,"Search text is too long.")
        like="%"+q.replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"
        rows=conn.execute(
            """SELECT id,patient_number,first_name,last_name,sex,date_of_birth,phone,email,blood_group,allergies,next_of_kin,consent_status,communication_consent,sha_member_number,sha_eligibility,created_at
               FROM patients WHERE facility_id=%s AND (first_name||' '||last_name ILIKE %s OR patient_number ILIKE %s OR phone ILIKE %s)
               ORDER BY last_name,first_name LIMIT 8""",(facility_id,like,like,like)).fetchall()
        audit(conn,auth,environ,"patient_search","patient","",{"results":len(rows)})
        return {"items":[map_patient(r,auth["role"] in ACCESS["patients.full"],auth["role"] in SHA_VIEW_ROLES) for r in rows]}

    if path=="/api/users" and method=="POST":
        require_permission(auth,"staff.write")
        email=valid_email(required_text(data,"email","Email",254))
        full_name=required_text(data,"name","Name",180)
        role=required_text(data,"role","Role",40)
        if role not in ROLE_LABELS: raise HttpError(400,"Select a valid staff role.")
        validate_password(data.get("temporary_password"))
        try:
            row=conn.execute(
                """INSERT INTO users(facility_id,email,full_name,role,department,password_hash,must_change_password)
                   VALUES(%s,%s,%s,%s,%s,%s,TRUE)
                   RETURNING id,full_name,role,department,email,is_active""",
                (facility_id,email,full_name,role,optional_text(data,"department",100),password_hash(data["temporary_password"])),
            ).fetchone()
        except psycopg.errors.UniqueViolation:
            raise HttpError(409,"A staff account already uses that email address.")
        audit(conn,auth,environ,"user_created","user",row["id"],{"role":role})
        return {"staff":map_user(row)},201

    if len(parts)==4 and parts[:2]==["api","users"] and parts[3]=="status" and method=="PATCH":
        require_permission(auth,"staff.write")
        if data.get("active") not in (True,False): raise HttpError(400,"Provide an active status.")
        row=conn.execute("SELECT id,is_active FROM users WHERE facility_id=%s AND id=%s FOR UPDATE",(facility_id,parts[2])).fetchone()
        if not row: raise HttpError(404,"Staff account not found.")
        if row["id"]==auth["user_id"] and not data["active"]: raise HttpError(409,"You cannot deactivate your own account.")
        conn.execute("UPDATE users SET is_active=%s WHERE facility_id=%s AND id=%s",(data["active"],facility_id,row["id"]))
        if not data["active"]: conn.execute("UPDATE sessions SET revoked_at=now() WHERE user_id=%s AND revoked_at IS NULL",(row["id"],))
        audit(conn,auth,environ,"user_status_changed","user",row["id"],{"active":data["active"]})
        return {"ok":True}

    if path=="/api/audit/verify" and method=="GET":
        require_permission(auth,"staff.read")
        result=verify_audit_chain(conn,facility_id)
        audit(conn,auth,environ,"audit_chain_verified","facility",facility_id,{"ok":result["ok"],"checked":result["checked"]})
        return result

    if path=="/api/audit" and method=="GET":
        require_permission(auth,"staff.read")
        rows=conn.execute(
            """SELECT id,actor_id,action,entity_type,entity_id,request_id,metadata,occurred_at
               FROM audit_logs WHERE facility_id=%s ORDER BY occurred_at DESC LIMIT 200""",
            (facility_id,),
        ).fetchall()
        return {"audit":[{"id":str(r["id"]),"actor_id":str(r["actor_id"] or ""),"action":r["action"],"entity_type":r["entity_type"],"entity_id":r["entity_id"],"request_id":r["request_id"],"metadata":r["metadata"],"occurred_at":r["occurred_at"].isoformat()} for r in rows]}

    if path=="/api/logout" and method=="POST":
        conn.execute("UPDATE sessions SET revoked_at=now() WHERE id_hash=%s",(auth["id_hash"],))
        audit(conn,auth,environ,"logout","session",auth["id_hash"][:12])
        return {"ok":True},200,[( "Set-Cookie",cookie_header(SESSION_COOKIE,"",0,True))]

    raise HttpError(404,"Endpoint not found.")


def session_user(auth):
    return {
        "id":str(auth["user_id"]),"name":auth["full_name"],"email":auth["email"],
        "role":ROLE_LABELS[auth["role"]],"role_key":auth["role"],
        "facility":{"code":auth["facility_code"],"name":auth["facility_name"]},
        "must_change_password":auth["must_change_password"],
        "mfa_enabled":bool(auth.get("totp_enabled_at")),
        "must_setup_mfa":bool(auth.get("mfa_required") and not auth.get("totp_enabled_at")),
    }


def handle_api(environ):
    method=environ["REQUEST_METHOD"].upper()
    path=environ.get("PATH_INFO","/")
    try:
        data=read_json(environ) if method in ("POST","PUT","PATCH","DELETE") else {}
        with connect() as conn:
            if path=="/api/health" and method=="GET":
                conn.execute("SELECT 1")
                return 200,{"status":"ok"},[]

            if path=="/api/public/queue" and method=="GET":
                token=environ.get("HTTP_X_QUEUE_TOKEN","")
                if not 20<=len(token)<=80: raise HttpError(401,"This display link is not valid. Ask an administrator for a new one.")
                facility=conn.execute("SELECT id,name FROM facilities WHERE queue_display_token_hash=%s",(hash_token("queue:"+token),)).fetchone()
                if not facility: raise HttpError(401,"This display link is not valid. Ask an administrator for a new one.")
                return 200,{"facility":facility["name"],**public_queue(conn,facility["id"])},[]

            if path.startswith("/api/mpesa/callback/") and method=="POST":
                if not hmac.compare_digest(path.rsplit("/",1)[-1],mpesa_callback_token()):
                    raise HttpError(404,"Endpoint not found.")
                outcome=apply_mpesa_result(conn,parse_stk_callback(data))
                if not outcome.get("ok"): LOG.warning("M-Pesa callback for an unknown checkout request was ignored.")
                return 200,{"ResultCode":0,"ResultDesc":"Accepted"},[]

            if path=="/api/session" and method=="GET":
                auth=get_auth(conn,environ)
                if auth:
                    return 200,{"user":session_user(auth),"csrfToken":auth["csrf_token"]},[]
                token=load_cookie(environ,PRE_CSRF_COOKIE) or secrets.token_urlsafe(32)
                header=cookie_header(PRE_CSRF_COOKIE,token,1800,False)
                return 200,{"user":None,"csrfToken":token},[("Set-Cookie",header)]

            if path=="/api/login" and method=="POST":
                pre_cookie=load_cookie(environ,PRE_CSRF_COOKIE)
                supplied=environ.get("HTTP_X_CSRF_TOKEN","")
                if not pre_cookie or not hmac.compare_digest(pre_cookie,supplied):
                    raise HttpError(403,"Refresh the sign-in page and try again.")
                facility_code=required_text(data,"facility_code","Facility code",40).upper()
                email=valid_email(required_text(data,"email","Email",254))
                password=data.get("password")
                if not isinstance(password,str) or len(password)>128: raise HttpError(401,"Facility, email or password is incorrect.")
                remote=client_ip(environ) or ""
                key=hashlib.sha256((remote+"|"+facility_code+"|"+email).encode()).hexdigest()
                attempts=conn.execute("SELECT count(*) AS n FROM login_attempts WHERE attempt_key=%s AND attempted_at>now()-interval '15 minutes'",(key,)).fetchone()["n"]
                if attempts>=10: raise HttpError(429,"Too many sign-in attempts. Try again in 15 minutes.")
                conn.execute("INSERT INTO login_attempts(attempt_key) VALUES(%s)",(key,))
                conn.execute("DELETE FROM login_attempts WHERE attempted_at<now()-interval '1 day'")
                user=conn.execute(
                    """SELECT u.*,u.id AS user_id,f.code AS facility_code,f.name AS facility_name
                       FROM users u JOIN facilities f ON f.id=u.facility_id
                       WHERE f.code=%s AND u.email=%s""",(facility_code,email),
                ).fetchone()
                if not user or not user["is_active"] or not password_matches(password,user["password_hash"]):
                    return 401,{"error":"Facility, email or password is incorrect."},[]
                conn.execute("DELETE FROM login_attempts WHERE attempt_key=%s",(key,))
                if user["totp_enabled_at"]:
                    challenge=secrets.token_urlsafe(32)
                    conn.execute("DELETE FROM login_challenges WHERE expires_at<now() OR user_id=%s",(user["id"],))
                    conn.execute("INSERT INTO login_challenges(id_hash,user_id,facility_id,expires_at) VALUES(%s,%s,%s,now()+(%s * interval '1 minute'))",
                                 (hash_token("mfa:"+challenge),user["id"],user["facility_id"],LOGIN_CHALLENGE_MINUTES))
                    return 200,{"mfa_required":True,"challenge":challenge},[]
                return start_session(conn,user,environ)

            handled=public_account_endpoint(conn,environ,method,path,data)
            if handled is not None:
                return handled if isinstance(handled,tuple) else (200,handled,[])

            auth=get_auth(conn,environ)
            if method in ("POST","PUT","PATCH","DELETE") and path!="/api/login":
                if path in ("/api/me/password","/api/me/mfa/setup","/api/me/mfa/enable","/api/logout"):
                    if not auth: raise HttpError(401,"Sign in to continue.")
                else:
                    require_auth(auth)
                supplied=environ.get("HTTP_X_CSRF_TOKEN","")
                if not supplied or not hmac.compare_digest(supplied,auth["csrf_token"]):
                    raise HttpError(403,"Your session token has expired. Refresh the page and try again.")
            idem=environ.get("HTTP_X_IDEMPOTENCY_KEY","")
            client_id=None
            if idem and auth and method in ("POST","PATCH"):
                try: client_id=uuid.UUID(idem)
                except ValueError: raise HttpError(400,"Invalid idempotency key.")
                prior=conn.execute("SELECT response FROM offline_sync_receipts WHERE facility_id=%s AND user_id=%s AND client_id=%s",(auth["facility_id"],auth["user_id"],client_id)).fetchone()
                if prior: return prior["response"]["status"],{**prior["response"]["payload"],"replayed":True},[]
            result=endpoint(conn,auth,environ,method,path,data)
            if isinstance(result,tuple):
                if isinstance(result[0],int):
                    status,payload,*extra=result
                else:
                    payload,status,*extra=result
                extra=extra[0] if extra else []
            else:
                status,payload,extra=200,result,[]
            if client_id and isinstance(payload,dict):
                stored=json.loads(json.dumps({"status":status,"payload":payload},default=lambda x:x.isoformat() if isinstance(x,(date,datetime)) else str(x)))
                conn.execute("INSERT INTO offline_sync_receipts(facility_id,user_id,client_id,record_type,response) VALUES(%s,%s,%s,%s,%s::jsonb)",
                             (auth["facility_id"],auth["user_id"],client_id,path[:80],json.dumps(stored)))
            return status,payload,extra
    except HttpError as exc:
        return exc.status,{"error":exc.message},[]
    except psycopg.errors.UniqueViolation:
        return 409,{"error":"That record conflicts with an existing facility record."},[]
    except psycopg.errors.ForeignKeyViolation:
        return 404,{"error":"Related facility record not found."},[]
    except (psycopg.errors.InvalidTextRepresentation,ValueError,TypeError):
        return 400,{"error":"The request contains an invalid value."},[]
    except psycopg.Error:
        LOG.exception("Database request failed")
        return 503,{"error":"The data service is temporarily unavailable."},[]


def secure_headers(environ):
    headers=[
        ("X-Content-Type-Options","nosniff"),
        ("X-Frame-Options","DENY"),
        ("Referrer-Policy","no-referrer"),
        ("Permissions-Policy","camera=(), microphone=(), geolocation=()"),
        ("Content-Security-Policy","default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"),
    ]
    if COOKIE_SECURE and environ.get("wsgi.url_scheme")=="https":
        headers.append(("Strict-Transport-Security","max-age=31536000; includeSubDomains"))
    return headers


def application(environ,start_response):
    environ["afya.request_id"]=uuid.uuid4().hex
    path=environ.get("PATH_INFO","/")
    if path in STATIC_FILES and environ.get("REQUEST_METHOD") in ("GET","HEAD"):
        filename,content_type=STATIC_FILES[path]
        try:
            body=(ROOT/filename).read_bytes()
            status=200
            headers=[("Content-Type",content_type),("Cache-Control","no-cache")]
        except OSError:
            status=404;body=b"Not found";headers=[("Content-Type","text/plain; charset=utf-8")]
    elif path.startswith("/api/"):
        status,payload,headers=handle_api(environ)
        body=json.dumps(payload,default=lambda x:x.isoformat() if isinstance(x,(date,datetime)) else str(x),separators=(",",":")).encode()
        headers=[("Content-Type","application/json; charset=utf-8"),("Cache-Control","no-store")]+headers
    else:
        status=404;body=b"Not found";headers=[("Content-Type","text/plain; charset=utf-8")]
    headers+=secure_headers(environ)
    headers.append(("Content-Length",str(len(body))))
    phrase={200:"OK",201:"Created",400:"Bad Request",401:"Unauthorized",403:"Forbidden",404:"Not Found",405:"Method Not Allowed",409:"Conflict",413:"Payload Too Large",429:"Too Many Requests",500:"Internal Server Error",502:"Bad Gateway",503:"Service Unavailable"}.get(status,"Error")
    start_response(str(status)+" "+phrase,headers)
    return [b"" if environ.get("REQUEST_METHOD")=="HEAD" else body]


# Vercel's Python runtime loads this WSGI callable. initialize() is not run here:
# run `python -c "import app; app.initialize()"` once against the database before deploying.
app = application


def seed_demo_content():
    """Add clearly fictional, idempotent sample records to the local demo facility (only when AFYA_DEMO_CONTENT=true)."""
    with connect() as conn:
        facility=conn.execute("SELECT id,name FROM facilities ORDER BY created_at LIMIT 1").fetchone()
        if not facility or conn.execute("SELECT 1 FROM demo_seed_runs WHERE facility_id=%s",(facility["id"],)).fetchone():
            return
        actor=conn.execute("SELECT id FROM users WHERE facility_id=%s AND role='facility_admin' ORDER BY created_at LIMIT 1",(facility["id"],)).fetchone()
        if not actor:
            return
        facility_id, actor_id=facility["id"],actor["id"]
        demo_people=[
            ("DEMO · Amina","Njeri","Female",date(1991,4,12),"DEMO ONLY — sample allergy entry",True),
            ("DEMO · Brian","Otieno","Male",date(1984,8,7),"",True),
            ("DEMO · Chebet","Wanjiku","Female",date(2000,2,21),"",False),
            ("DEMO · David","Kiprop","Male",date(1976,11,3),"",False),
        ]
        patients={}
        for index,(first,last,sex,dob,allergies,comm_consent) in enumerate(demo_people,1):
            row=conn.execute("""INSERT INTO patients(facility_id,patient_number,first_name,last_name,sex,date_of_birth,allergies,consent_status,communication_consent,created_by)
              VALUES(%s,%s,%s,%s,%s,%s,%s,'Recorded',%s,%s) RETURNING id""",
              (facility_id,f"DEMO-{1000+index}",first,last,sex,dob,allergies,comm_consent,actor_id)).fetchone()
            patients[first]=row["id"]

        partner_code="AFYA-DEMO-PARTNER"
        partner=conn.execute("SELECT id,name FROM facilities WHERE code=%s",(partner_code,)).fetchone()
        if not partner:
            partner=conn.execute("INSERT INTO facilities(code,name) VALUES(%s,%s) RETURNING id,name",(partner_code,"DEMO · Lakeview Community Hospital")).fetchone()
        partner_id=partner["id"]
        partner_patient=conn.execute("""INSERT INTO patients(facility_id,patient_number,first_name,last_name,sex,date_of_birth,allergies,consent_status,created_by)
          VALUES(%s,'DEMO-9001','DEMO · Wairimu','Moraa','Female',%s,'','Recorded',NULL) RETURNING id""",
          (partner_id,date(1995,6,18))).fetchone()["id"]

        med_a=conn.execute("""INSERT INTO medicines(facility_id,name,category,stock,reorder_level,unit,expiry)
          VALUES(%s,'DEMO · Sample tablets','DEMO training stock',18,8,'tablets',%s) RETURNING id""",
          (facility_id,date.today()+timedelta(days=300))).fetchone()["id"]
        med_b=conn.execute("""INSERT INTO medicines(facility_id,name,category,stock,reorder_level,unit,expiry)
          VALUES(%s,'DEMO · Sample supplies','DEMO training stock',2,10,'packs',%s) RETURNING id""",
          (facility_id,date.today()+timedelta(days=500))).fetchone()["id"]
        conn.execute("INSERT INTO stock_movements(facility_id,medicine_id,quantity_delta,reason,created_by) VALUES(%s,%s,18,'DEMO ONLY — sample opening balance',%s),(%s,%s,2,'DEMO ONLY — sample opening balance',%s)",
          (facility_id,med_a,actor_id,facility_id,med_b,actor_id))

        now=now_local()
        conn.execute("""INSERT INTO appointments(facility_id,patient_id,scheduled_at,clinician,visit_type,status,note,created_by)
          VALUES(%s,%s,%s,'DEMO · Dr Sample','DEMO · Consultation','Checked in','DEMO ONLY — fictional appointment',%s),
                (%s,%s,%s,'DEMO · Dr Sample','DEMO · Follow-up','Scheduled','DEMO ONLY — fictional appointment',%s),
                (%s,%s,%s,'DEMO · Dr Sample','DEMO · Review','No-show','DEMO ONLY — fictional appointment',%s)""",
          (facility_id,patients["DEMO · Amina"],now-timedelta(minutes=12),actor_id,
           facility_id,patients["DEMO · Brian"],now+timedelta(minutes=35),actor_id,
           facility_id,patients["DEMO · David"],now-timedelta(days=1),actor_id))
        conn.execute("""INSERT INTO encounters(facility_id,patient_id,encounter_at,clinician,diagnosis,notes,vitals,follow_up,subjective,objective,assessment,plan,created_by)
          VALUES(%s,%s,%s,'DEMO · Dr Sample','DEMO · Routine review','DEMO ONLY — fictional note for interface demonstration. Not clinical guidance.','DEMO ONLY · illustrative vitals','DEMO ONLY · review next week','DEMO ONLY · sample history','DEMO ONLY · sample observation','DEMO ONLY · sample assessment','DEMO ONLY · sample plan',%s)""",
          (facility_id,patients["DEMO · Amina"],now-timedelta(days=2),actor_id))

        lab_validated=conn.execute("""INSERT INTO lab_requests(facility_id,patient_id,test_name,priority,status,result,requested_at,validated_by,validated_at,created_by)
          VALUES(%s,%s,'DEMO · Sample laboratory panel','Routine','Validated','DEMO ONLY — illustrative result, not a clinical result',%s,%s,%s,%s) RETURNING id""",
          (facility_id,patients["DEMO · Amina"],now-timedelta(hours=5),actor_id,now-timedelta(hours=2),actor_id)).fetchone()["id"]
        conn.execute("INSERT INTO lab_requests(facility_id,patient_id,test_name,priority,status,requested_at,created_by) VALUES(%s,%s,'DEMO · Pending sample request','Routine','Pending',%s,%s)",
          (facility_id,patients["DEMO · Chebet"],now-timedelta(hours=1),actor_id))

        for pid,program,label,due in ((patients["DEMO · Amina"],"preventive","DEMO · Preventive follow-up",now.date()-timedelta(days=2)),(patients["DEMO · Brian"],"hypertension","DEMO · Chronic-care review",now.date()+timedelta(days=7))):
            conn.execute("INSERT INTO care_enrollments(facility_id,patient_id,program_key,label,next_due,notes,created_by) VALUES(%s,%s,%s,%s,%s,'DEMO ONLY — fictional care-gap record',%s)",(facility_id,pid,program,label,due,actor_id))

        conn.execute("INSERT INTO prescriptions(facility_id,patient_id,medicine_id,quantity,dosage,frequency,duration,prescriber,created_by,safety_warning) VALUES(%s,%s,%s,6,'DEMO ONLY · sample dose','DEMO ONLY · sample frequency','DEMO ONLY · sample duration','DEMO · Dr Sample',%s,'DEMO ONLY — pharmacist review example; do not dispense')",
          (facility_id,patients["DEMO · Amina"],med_a,actor_id))
        conn.execute("INSERT INTO prescriptions(facility_id,patient_id,medicine_id,quantity,dosage,frequency,duration,prescriber,created_by) VALUES(%s,%s,%s,4,'DEMO ONLY · sample dose','DEMO ONLY · sample frequency','DEMO ONLY · sample duration','DEMO · Dr Sample',%s)",
          (facility_id,patients["DEMO · Brian"],med_b,actor_id))
        conn.execute("INSERT INTO invoices(facility_id,patient_id,description,amount_kes,status,created_by) VALUES(%s,%s,'DEMO · Sample service charge',750,'Pending',%s),(%s,%s,'DEMO · Sample paid service',1200,'Paid',%s)",
          (facility_id,patients["DEMO · Brian"],actor_id,facility_id,patients["DEMO · Chebet"],actor_id))
        conn.execute("INSERT INTO patient_messages(facility_id,patient_id,channel,destination,message,status,consent_at_creation,created_by) VALUES(%s,%s,'SMS','DEMO-NOT-DELIVERABLE','[DEMO ONLY] Example appointment reminder. No message was sent.','Queued',TRUE,%s)",
          (facility_id,patients["DEMO · Brian"],actor_id))
        conn.execute("UPDATE lab_requests SET review_note='DEMO ONLY — sample review complete',reviewed_by=%s,reviewed_at=now() WHERE id=%s",(actor_id,lab_validated))

        def demo_handoff(origin_id,dest_id,patient_id,destination,reason,recorded_by,source_name):
            conn.execute("INSERT INTO patient_sharing_consents(facility_id,patient_id,purpose,granted,consent_method,evidence_reference,expires_at,recorded_by) VALUES(%s,%s,'referral',TRUE,'Written','DEMO ONLY · consent example',%s,%s)",
              (origin_id,patient_id,now+timedelta(days=30),recorded_by))
            referral=conn.execute("""INSERT INTO referrals(facility_id,patient_id,destination,destination_facility_id,reason,priority,status,sent_at,created_by)
              VALUES(%s,%s,%s,%s,%s,'Routine','Sent',now(),%s) RETURNING id""",(origin_id,patient_id,destination,dest_id,reason,recorded_by)).fetchone()
            bundle=patient_passport(conn,origin_id,patient_id,source_name)
            conn.execute("INSERT INTO care_handoffs(origin_facility_id,destination_facility_id,referral_id,patient_id,summary) VALUES(%s,%s,%s,%s,%s::jsonb)",
              (origin_id,dest_id,referral["id"],patient_id,json.dumps(bundle)))

        demo_handoff(facility_id,partner_id,patients["DEMO · Brian"],partner["name"],"DEMO · Sample referral hand-off",actor_id,facility["name"])
        demo_handoff(partner_id,facility_id,partner_patient,facility["name"],"DEMO · Incoming sample referral",None,partner["name"])
        conn.execute("INSERT INTO demo_seed_runs(facility_id) VALUES(%s)",(facility_id,))
        audit(conn,{"facility_id":facility_id,"user_id":actor_id}, {"afya.request_id":"demo-seed","REMOTE_ADDR":"127.0.0.1"},"demo_content_seeded","facility",facility_id,{"fictional_records":True})
        LOG.info("Added fictional demo records to the local AFYACORE workspace.")


def initialize():
    if len(SECRET_KEY.encode())<32:
        raise RuntimeError("AFYA_SECRET_KEY must contain at least 32 characters.")
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is required.")
    migrations=sorted((ROOT/"migrations").glob("*.sql"))
    with connect() as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('afycore_schema'))")
        conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())")
        for migration_path in migrations:
            version=migration_path.stem.split("_",1)[0]+"_"+migration_path.stem.split("_",1)[1]
            applied=conn.execute("SELECT 1 FROM schema_migrations WHERE version=%s",(version,)).fetchone()
            if not applied:
                migration=migration_path.read_text(encoding="utf-8")
                for statement in migration.split(";"):
                    if statement.strip(): conn.execute(statement)
                conn.execute("INSERT INTO schema_migrations(version) VALUES(%s)",(version,))
    with connect() as conn:
        facilities=conn.execute("SELECT id FROM facilities LIMIT 1").fetchone()
        if not facilities:
            code=os.environ.get("AFYA_BOOTSTRAP_FACILITY_CODE","").strip().upper()
            name=os.environ.get("AFYA_BOOTSTRAP_FACILITY_NAME","").strip()
            email=os.environ.get("AFYA_BOOTSTRAP_EMAIL","").strip().lower()
            password=os.environ.get("AFYA_BOOTSTRAP_PASSWORD","")
            if not all((code,name,email,password)):
                raise RuntimeError("First launch requires AFYA_BOOTSTRAP_FACILITY_CODE, AFYA_BOOTSTRAP_FACILITY_NAME, AFYA_BOOTSTRAP_EMAIL and AFYA_BOOTSTRAP_PASSWORD.")
            validate_password(password)
            if not re.fullmatch(r"[A-Z0-9-]{3,40}",code):
                raise RuntimeError("Facility code must use 3–40 letters, numbers or hyphens.")
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+",email):
                raise RuntimeError("AFYA_BOOTSTRAP_EMAIL is not valid.")
            facility=conn.execute("INSERT INTO facilities(code,name) VALUES(%s,%s) RETURNING id",(code,name[:180])).fetchone()
            conn.execute(
                """INSERT INTO users(facility_id,email,full_name,role,department,password_hash,must_change_password)
                   VALUES(%s,%s,%s,'facility_admin','Administration',%s,TRUE)""",
                (facility["id"],email,os.environ.get("AFYA_BOOTSTRAP_ADMIN_NAME","Facility administrator")[:180],password_hash(password)),
            )
            LOG.warning("Created initial facility and administrator from bootstrap environment settings.")
    if os.environ.get("AFYA_DEMO_CONTENT", "false").lower() == "true":
        seed_demo_content()


if __name__ == "__main__":
    from waitress import serve
    initialize()
    serve(application,host="0.0.0.0",port=int(os.environ.get("PORT","8000")),threads=int(os.environ.get("AFYA_WEB_THREADS","8")),url_scheme="https" if COOKIE_SECURE else "http")

