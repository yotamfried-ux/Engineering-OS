CREATE TABLE verification_fixture.webhook_deliveries (
    event_id text PRIMARY KEY,
    payload_hash text NOT NULL CHECK (payload_hash ~ '^[0-9a-f]{64}$')
);
CREATE TABLE verification_fixture.payment_credits (
    event_id text PRIMARY KEY REFERENCES verification_fixture.webhook_deliveries,
    amount_minor integer NOT NULL CONSTRAINT fixture_credit_amount_range
        CHECK (amount_minor BETWEEN 1 AND 100000),
    currency text NOT NULL CHECK (currency = 'USD')
);
GRANT USAGE ON SCHEMA verification_fixture TO fixture_webhook;
GRANT SELECT (event_id, payload_hash), INSERT ON verification_fixture.webhook_deliveries TO fixture_webhook;
GRANT INSERT ON verification_fixture.payment_credits TO fixture_webhook;
