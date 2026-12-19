-- Facility-level integration settings entered by a facility administrator in the app.
-- Values here override the server environment for that facility.
-- Secret values are stored only as AES-GCM ciphertext and are never returned to the browser.
CREATE TABLE IF NOT EXISTS integration_settings (
  facility_id UUID NOT NULL REFERENCES facilities(id),
  setting_key TEXT NOT NULL CHECK (setting_key IN ('MPESA_ENV','MPESA_CONSUMER_KEY','MPESA_CONSUMER_SECRET','MPESA_SHORTCODE','MPESA_PASSKEY','MPESA_CALLBACK_URL','SMS_PROVIDER','AT_USERNAME','AT_API_KEY','AT_SENDER_ID')),
  setting_value TEXT NOT NULL CHECK (length(setting_value) <= 4000),
  is_secret BOOLEAN NOT NULL DEFAULT FALSE,
  hint TEXT NOT NULL DEFAULT '' CHECK (length(hint) <= 8),
  updated_by UUID REFERENCES users(id),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (facility_id, setting_key)
);
