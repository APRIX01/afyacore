CREATE TABLE IF NOT EXISTS facilities (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  next_patient_number BIGINT NOT NULL DEFAULT 1001,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  email TEXT NOT NULL,
  full_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('facility_admin','receptionist','clinician','nurse','laboratory','pharmacist','cashier','procurement')),
  department TEXT NOT NULL DEFAULT '',
  password_hash TEXT NOT NULL,
  is_active BOOLEAN NOT NULL DEFAULT TRUE,
  must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, email),
  UNIQUE (facility_id, id)
);

CREATE TABLE IF NOT EXISTS sessions (
  id_hash TEXT PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE CASCADE,
  csrf_token TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS sessions_user_idx ON sessions(user_id);

CREATE TABLE IF NOT EXISTS login_attempts (
  attempt_key TEXT NOT NULL,
  attempted_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS login_attempts_key_time_idx ON login_attempts(attempt_key, attempted_at);

CREATE TABLE IF NOT EXISTS patients (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_number TEXT NOT NULL,
  first_name TEXT NOT NULL,
  last_name TEXT NOT NULL,
  sex TEXT NOT NULL,
  date_of_birth DATE,
  phone TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  blood_group TEXT NOT NULL DEFAULT '',
  allergies TEXT NOT NULL DEFAULT '',
  next_of_kin TEXT NOT NULL DEFAULT '',
  consent_status TEXT NOT NULL DEFAULT 'Not recorded' CHECK (consent_status IN ('Not recorded','Recorded')),
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, patient_number),
  UNIQUE (facility_id, id)
);
CREATE INDEX IF NOT EXISTS patients_name_idx ON patients(facility_id, last_name, first_name);

CREATE TABLE IF NOT EXISTS appointments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  scheduled_at TIMESTAMPTZ NOT NULL,
  clinician TEXT NOT NULL,
  visit_type TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Scheduled' CHECK (status IN ('Scheduled','Checked in','Completed','Cancelled')),
  note TEXT NOT NULL DEFAULT '',
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS appointments_schedule_idx ON appointments(facility_id, scheduled_at);

CREATE TABLE IF NOT EXISTS encounters (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  encounter_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  clinician TEXT NOT NULL,
  diagnosis TEXT NOT NULL,
  notes TEXT NOT NULL,
  vitals TEXT NOT NULL DEFAULT '',
  follow_up TEXT NOT NULL DEFAULT '',
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS encounters_patient_idx ON encounters(facility_id, patient_id, encounter_at DESC);

CREATE TABLE IF NOT EXISTS invoices (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  description TEXT NOT NULL,
  amount_kes BIGINT NOT NULL CHECK (amount_kes > 0),
  status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending','Paid','Void')),
  method TEXT NOT NULL DEFAULT '',
  paid_at TIMESTAMPTZ,
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS invoices_date_idx ON invoices(facility_id, created_at DESC);

CREATE TABLE IF NOT EXISTS medicines (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  name TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT '',
  stock INTEGER NOT NULL DEFAULT 0 CHECK (stock >= 0),
  reorder_level INTEGER NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
  unit TEXT NOT NULL,
  expiry DATE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id)
);

CREATE TABLE IF NOT EXISTS prescriptions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  medicine_id UUID NOT NULL,
  quantity INTEGER NOT NULL CHECK (quantity > 0),
  dosage TEXT NOT NULL,
  frequency TEXT NOT NULL,
  duration TEXT NOT NULL,
  prescriber TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Ordered' CHECK (status IN ('Ordered','Dispensed','Cancelled')),
  created_by UUID REFERENCES users(id),
  dispensed_by UUID REFERENCES users(id),
  dispensed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  FOREIGN KEY (facility_id, medicine_id) REFERENCES medicines(facility_id, id)
);
CREATE INDEX IF NOT EXISTS prescriptions_status_idx ON prescriptions(facility_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS stock_movements (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  medicine_id UUID NOT NULL,
  quantity_delta INTEGER NOT NULL CHECK (quantity_delta <> 0),
  reason TEXT NOT NULL,
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, medicine_id) REFERENCES medicines(facility_id, id)
);

CREATE TABLE IF NOT EXISTS lab_requests (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  test_name TEXT NOT NULL,
  priority TEXT NOT NULL DEFAULT 'Routine' CHECK (priority IN ('Routine','Urgent')),
  status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending','Processing','Validated','Cancelled')),
  result TEXT NOT NULL DEFAULT '',
  requested_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  validated_by UUID REFERENCES users(id),
  validated_at TIMESTAMPTZ,
  created_by UUID REFERENCES users(id),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS labs_status_idx ON lab_requests(facility_id, status, requested_at DESC);

CREATE TABLE IF NOT EXISTS audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  actor_id UUID REFERENCES users(id),
  action TEXT NOT NULL,
  entity_type TEXT NOT NULL,
  entity_id TEXT NOT NULL DEFAULT '',
  request_id TEXT NOT NULL DEFAULT '',
  ip_address INET,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  occurred_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS audit_logs_facility_time_idx ON audit_logs(facility_id, occurred_at DESC);
