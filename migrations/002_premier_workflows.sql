ALTER TABLE appointments DROP CONSTRAINT IF EXISTS appointments_status_check;
ALTER TABLE appointments ADD CONSTRAINT appointments_status_check
  CHECK (status IN ('Scheduled','Checked in','Completed','Cancelled','No show'));

ALTER TABLE patients ADD COLUMN IF NOT EXISTS communication_consent BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS subjective TEXT NOT NULL DEFAULT '';
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS objective TEXT NOT NULL DEFAULT '';
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS assessment TEXT NOT NULL DEFAULT '';
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS plan TEXT NOT NULL DEFAULT '';
ALTER TABLE lab_requests ADD COLUMN IF NOT EXISTS reviewed_by UUID REFERENCES users(id);
ALTER TABLE lab_requests ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
ALTER TABLE lab_requests ADD COLUMN IF NOT EXISTS review_note TEXT NOT NULL DEFAULT '';
ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS safety_warning TEXT NOT NULL DEFAULT '';
ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS safety_reviewed_by UUID REFERENCES users(id);
ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS safety_reviewed_at TIMESTAMPTZ;
ALTER TABLE prescriptions ADD COLUMN IF NOT EXISTS safety_review_note TEXT NOT NULL DEFAULT '';

CREATE TABLE IF NOT EXISTS care_enrollments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  program_key TEXT NOT NULL CHECK (program_key IN ('maternal','hypertension','diabetes','preventive','other')),
  label TEXT NOT NULL,
  next_due DATE NOT NULL,
  status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active','Completed','Paused','Cancelled')),
  notes TEXT NOT NULL DEFAULT '',
  created_by UUID REFERENCES users(id),
  completed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS care_enrollments_due_idx ON care_enrollments(facility_id, status, next_due);

CREATE TABLE IF NOT EXISTS referrals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  destination TEXT NOT NULL,
  reason TEXT NOT NULL,
  priority TEXT NOT NULL DEFAULT 'Routine' CHECK (priority IN ('Routine','Urgent')),
  status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft','Sent','Acknowledged','Completed','Cancelled')),
  sent_at TIMESTAMPTZ,
  acknowledged_at TIMESTAMPTZ,
  completed_at TIMESTAMPTZ,
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS referrals_status_idx ON referrals(facility_id, status, created_at DESC);

CREATE TABLE IF NOT EXISTS patient_sharing_consents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  purpose TEXT NOT NULL CHECK (purpose IN ('care_passport','referral')),
  granted BOOLEAN NOT NULL,
  consent_method TEXT NOT NULL DEFAULT '',
  evidence_reference TEXT NOT NULL DEFAULT '',
  expires_at TIMESTAMPTZ,
  recorded_by UUID REFERENCES users(id),
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS patient_sharing_consents_idx ON patient_sharing_consents(facility_id, patient_id, purpose, recorded_at DESC);

CREATE TABLE IF NOT EXISTS patient_messages (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  channel TEXT NOT NULL CHECK (channel IN ('SMS','WhatsApp')),
  destination TEXT NOT NULL,
  message TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'Queued' CHECK (status IN ('Queued','Sent','Failed','Cancelled')),
  scheduled_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  consent_at_creation BOOLEAN NOT NULL,
  provider_reference TEXT NOT NULL DEFAULT '',
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  sent_at TIMESTAMPTZ,
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS patient_messages_queue_idx ON patient_messages(facility_id, status, scheduled_at);

CREATE TABLE IF NOT EXISTS offline_sync_receipts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  user_id UUID NOT NULL REFERENCES users(id),
  client_id UUID NOT NULL,
  record_type TEXT NOT NULL,
  response JSONB NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, user_id, client_id)
);
