-- 005: Kenya operations (M-Pesa, SHA claims, SMS outbox, pharmacy batches, triage queue, maternal & child health).
-- Additive only: new tables, new nullable/defaulted columns and opening batches derived from existing stock.

-- M-Pesa STK push
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS amount_paid_kes BIGINT NOT NULL DEFAULT 0;
CREATE TABLE IF NOT EXISTS mpesa_payments (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  invoice_id UUID NOT NULL,
  phone TEXT NOT NULL,
  amount_kes BIGINT NOT NULL CHECK (amount_kes > 0),
  mode TEXT NOT NULL CHECK (mode IN ('stub','sandbox','production')),
  status TEXT NOT NULL DEFAULT 'Pending' CHECK (status IN ('Pending','Paid','Failed','Cancelled')),
  merchant_request_id TEXT NOT NULL DEFAULT '',
  checkout_request_id TEXT NOT NULL UNIQUE,
  result_code INTEGER,
  result_desc TEXT NOT NULL DEFAULT '',
  mpesa_receipt TEXT NOT NULL DEFAULT '',
  amount_paid_kes BIGINT,
  requested_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  completed_at TIMESTAMPTZ,
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, invoice_id) REFERENCES invoices(facility_id, id)
);
CREATE INDEX IF NOT EXISTS mpesa_payments_invoice_idx ON mpesa_payments(facility_id, invoice_id, created_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS mpesa_payments_receipt_uq ON mpesa_payments(mpesa_receipt) WHERE mpesa_receipt <> '';

-- SHA membership and claims
ALTER TABLE patients ADD COLUMN IF NOT EXISTS sha_member_number TEXT NOT NULL DEFAULT '';
ALTER TABLE patients ADD COLUMN IF NOT EXISTS sha_eligibility TEXT NOT NULL DEFAULT 'Not checked' CHECK (sha_eligibility IN ('Not checked','Pending manual check','Eligible','Not eligible'));
ALTER TABLE patients ADD COLUMN IF NOT EXISTS sha_checked_at TIMESTAMPTZ;
CREATE TABLE IF NOT EXISTS sha_claims (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  claim_number TEXT NOT NULL,
  patient_id UUID NOT NULL,
  encounter_id UUID,
  member_number TEXT NOT NULL DEFAULT '',
  diagnosis TEXT NOT NULL,
  icd10_code TEXT NOT NULL,
  services JSONB NOT NULL DEFAULT '[]'::jsonb,
  amount_claimed_kes BIGINT NOT NULL CHECK (amount_claimed_kes > 0),
  status TEXT NOT NULL DEFAULT 'Draft' CHECK (status IN ('Draft','Submitted','Approved','Rejected','Paid')),
  rejection_reason TEXT NOT NULL DEFAULT '',
  amount_paid_kes BIGINT,
  submitted_at TIMESTAMPTZ,
  decided_at TIMESTAMPTZ,
  paid_at TIMESTAMPTZ,
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  UNIQUE (facility_id, claim_number),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  FOREIGN KEY (facility_id, encounter_id) REFERENCES encounters(facility_id, id)
);
CREATE INDEX IF NOT EXISTS sha_claims_status_idx ON sha_claims(facility_id, status, created_at DESC);

-- SMS outbox (stub or Africa's Talking)
CREATE TABLE IF NOT EXISTS sms_outbox (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  message_id UUID,
  template TEXT NOT NULL,
  destination TEXT NOT NULL,
  body TEXT NOT NULL,
  provider TEXT NOT NULL CHECK (provider IN ('stub','africastalking')),
  status TEXT NOT NULL CHECK (status IN ('Test-only','Sent','Failed')),
  provider_reference TEXT NOT NULL DEFAULT '',
  error TEXT NOT NULL DEFAULT '',
  dedupe_key TEXT,
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  UNIQUE (facility_id, dedupe_key),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS sms_outbox_created_idx ON sms_outbox(facility_id, created_at DESC);

-- Pharmacy batches (FEFO)
CREATE TABLE IF NOT EXISTS medicine_batches (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  medicine_id UUID NOT NULL,
  batch_number TEXT NOT NULL,
  expiry DATE,
  quantity INTEGER NOT NULL DEFAULT 0 CHECK (quantity >= 0),
  unit_cost_kes NUMERIC(12,2) NOT NULL DEFAULT 0 CHECK (unit_cost_kes >= 0),
  received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  created_by UUID REFERENCES users(id),
  UNIQUE (facility_id, id),
  UNIQUE (facility_id, medicine_id, batch_number),
  FOREIGN KEY (facility_id, medicine_id) REFERENCES medicines(facility_id, id)
);
CREATE INDEX IF NOT EXISTS medicine_batches_fefo_idx ON medicine_batches(facility_id, medicine_id, expiry);
ALTER TABLE stock_movements ADD COLUMN IF NOT EXISTS batch_id UUID;
INSERT INTO medicine_batches(facility_id, medicine_id, batch_number, expiry, quantity)
  SELECT m.facility_id, m.id, 'OPENING', m.expiry, m.stock FROM medicines m
  WHERE m.stock > 0 AND NOT EXISTS (SELECT 1 FROM medicine_batches b WHERE b.facility_id = m.facility_id AND b.medicine_id = m.id);

-- Triage and queue
ALTER TABLE appointments ADD COLUMN IF NOT EXISTS triage_level TEXT CHECK (triage_level IN ('Emergency','Urgent','Routine'));
ALTER TABLE appointments ADD COLUMN IF NOT EXISTS queue_number INTEGER;
ALTER TABLE appointments ADD COLUMN IF NOT EXISTS queue_date DATE;
ALTER TABLE appointments ADD COLUMN IF NOT EXISTS room TEXT NOT NULL DEFAULT '';
ALTER TABLE appointments ADD COLUMN IF NOT EXISTS called_at TIMESTAMPTZ;
CREATE UNIQUE INDEX IF NOT EXISTS appointments_queue_number_uq ON appointments(facility_id, queue_date, queue_number) WHERE queue_number IS NOT NULL;
ALTER TABLE facilities ADD COLUMN IF NOT EXISTS queue_display_token_hash TEXT;

-- Maternal and child health
CREATE TABLE IF NOT EXISTS anc_profiles (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  lmp DATE NOT NULL,
  edd DATE NOT NULL,
  gravida SMALLINT NOT NULL CHECK (gravida BETWEEN 1 AND 30),
  parity SMALLINT NOT NULL CHECK (parity BETWEEN 0 AND 30),
  status TEXT NOT NULL DEFAULT 'Active' CHECK (status IN ('Active','Delivered','Closed')),
  notes TEXT NOT NULL DEFAULT '',
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE UNIQUE INDEX IF NOT EXISTS anc_profiles_active_uq ON anc_profiles(facility_id, patient_id) WHERE status = 'Active';
CREATE TABLE IF NOT EXISTS anc_contacts (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  profile_id UUID NOT NULL,
  contact_number SMALLINT NOT NULL CHECK (contact_number BETWEEN 1 AND 8),
  visit_date DATE NOT NULL,
  recorded_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, profile_id, contact_number),
  FOREIGN KEY (facility_id, profile_id) REFERENCES anc_profiles(facility_id, id)
);
CREATE TABLE IF NOT EXISTS growth_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  measured_on DATE NOT NULL,
  weight_kg NUMERIC(5,2) CHECK (weight_kg BETWEEN 0.3 AND 80),
  height_cm NUMERIC(5,1) CHECK (height_cm BETWEEN 20 AND 200),
  muac_cm NUMERIC(4,1) CHECK (muac_cm BETWEEN 5 AND 40),
  recorded_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS growth_records_patient_idx ON growth_records(facility_id, patient_id, measured_on);
CREATE TABLE IF NOT EXISTS immunisations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id),
  patient_id UUID NOT NULL,
  vaccine_code TEXT NOT NULL,
  given_on DATE NOT NULL,
  batch TEXT NOT NULL DEFAULT '',
  recorded_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, patient_id, vaccine_code),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
