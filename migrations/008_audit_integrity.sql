-- Tamper-evident audit trail (Digital Health HIM Procedures Regulations 2025, reg. 12(c)):
-- every new audit event carries a SHA-256 hash of its content and of the facility's previous event,
-- so an edited, removed or reordered event breaks the chain. The database also refuses to change
-- or delete audit events: UPDATE and DELETE on audit_logs do nothing.
ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS chain_seq BIGINT;
ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS prev_hash TEXT;
ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS row_hash TEXT;
CREATE UNIQUE INDEX IF NOT EXISTS audit_logs_chain_idx ON audit_logs(facility_id, chain_seq) WHERE chain_seq IS NOT NULL;
CREATE OR REPLACE RULE audit_logs_no_update AS ON UPDATE TO audit_logs DO INSTEAD NOTHING;
CREATE OR REPLACE RULE audit_logs_no_delete AS ON DELETE TO audit_logs DO INSTEAD NOTHING
