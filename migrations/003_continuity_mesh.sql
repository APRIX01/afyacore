ALTER TABLE referrals ADD COLUMN IF NOT EXISTS destination_facility_id UUID REFERENCES facilities(id);

CREATE TABLE IF NOT EXISTS care_handoffs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  origin_facility_id UUID NOT NULL REFERENCES facilities(id),
  destination_facility_id UUID NOT NULL REFERENCES facilities(id),
  referral_id UUID NOT NULL UNIQUE,
  patient_id UUID NOT NULL,
  summary JSONB NOT NULL,
  status TEXT NOT NULL DEFAULT 'Sent' CHECK (status IN ('Sent','Acknowledged','Completed','Cancelled')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  acknowledged_at TIMESTAMPTZ,
  acknowledged_by UUID REFERENCES users(id),
  completed_at TIMESTAMPTZ,
  completed_by UUID REFERENCES users(id),
  FOREIGN KEY (origin_facility_id, referral_id) REFERENCES referrals(facility_id, id),
  FOREIGN KEY (origin_facility_id, patient_id) REFERENCES patients(facility_id, id)
);
CREATE INDEX IF NOT EXISTS care_handoffs_inbox_idx ON care_handoffs(destination_facility_id, status, created_at DESC);
CREATE INDEX IF NOT EXISTS care_handoffs_outbox_idx ON care_handoffs(origin_facility_id, status, created_at DESC);
