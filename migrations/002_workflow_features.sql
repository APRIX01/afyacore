ALTER TABLE appointments ADD COLUMN IF NOT EXISTS reminder_requested BOOLEAN NOT NULL DEFAULT FALSE;
ALTER TABLE appointments DROP CONSTRAINT IF EXISTS appointments_status_check;
UPDATE appointments SET status='No-show' WHERE status='No show';
ALTER TABLE appointments ADD CONSTRAINT appointments_status_check CHECK (status IN ('Scheduled','Checked in','Completed','Cancelled','No-show'));
CREATE TABLE IF NOT EXISTS appointment_waitlist (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id UUID NOT NULL REFERENCES facilities(id) ON DELETE CASCADE,
  patient_id UUID NOT NULL,
  preferred_date DATE,
  visit_type TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'Waiting' CHECK (status IN ('Waiting','Scheduled','Cancelled')),
  created_by UUID REFERENCES users(id),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS waitlist_facility_status_idx ON appointment_waitlist(facility_id, status, created_at);
