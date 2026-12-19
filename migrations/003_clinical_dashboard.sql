ALTER TABLE appointments ADD COLUMN IF NOT EXISTS checked_in_at TIMESTAMPTZ;
UPDATE appointments SET checked_in_at=scheduled_at WHERE status='Checked in' AND checked_in_at IS NULL;
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS bp_systolic SMALLINT CHECK (bp_systolic BETWEEN 40 AND 300);
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS bp_diastolic SMALLINT CHECK (bp_diastolic BETWEEN 20 AND 200);
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS pulse SMALLINT CHECK (pulse BETWEEN 20 AND 250);
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS temperature_c NUMERIC(4,1) CHECK (temperature_c BETWEEN 25 AND 45);
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS spo2 SMALLINT CHECK (spo2 BETWEEN 50 AND 100);
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS resp_rate SMALLINT CHECK (resp_rate BETWEEN 4 AND 80);
ALTER TABLE encounters ADD COLUMN IF NOT EXISTS weight_kg NUMERIC(5,1) CHECK (weight_kg BETWEEN 0.3 AND 400);
ALTER TABLE lab_requests ADD COLUMN IF NOT EXISTS reviewed_by UUID REFERENCES users(id);
ALTER TABLE lab_requests ADD COLUMN IF NOT EXISTS reviewed_at TIMESTAMPTZ;
CREATE INDEX IF NOT EXISTS labs_review_idx ON lab_requests(facility_id, status, reviewed_at)
