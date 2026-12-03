CREATE ROLE fixture_tenant_a NOLOGIN NOSUPERUSER NOBYPASSRLS;
CREATE ROLE fixture_tenant_b NOLOGIN NOSUPERUSER NOBYPASSRLS;

CREATE SCHEMA verification_fixture;
CREATE TABLE verification_fixture.bookings (
    tenant name NOT NULL,
    booking_id integer NOT NULL,
    seats integer NOT NULL CHECK (seats > 0),
    PRIMARY KEY (tenant, booking_id)
);

INSERT INTO verification_fixture.bookings VALUES
    ('fixture_tenant_a', 101, 2),
    ('fixture_tenant_b', 201, 3);

ALTER TABLE verification_fixture.bookings ENABLE ROW LEVEL SECURITY;
ALTER TABLE verification_fixture.bookings FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON verification_fixture.bookings
    USING (tenant = current_user)
    WITH CHECK (tenant = current_user);
GRANT USAGE ON SCHEMA verification_fixture TO fixture_tenant_a, fixture_tenant_b;
GRANT SELECT, INSERT, UPDATE, DELETE ON verification_fixture.bookings
    TO fixture_tenant_a, fixture_tenant_b;
