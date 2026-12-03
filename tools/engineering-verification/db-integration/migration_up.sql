BEGIN;
ALTER TABLE verification_fixture.bookings ADD COLUMN client_note text;
COMMIT;

SET ROLE fixture_tenant_a;
INSERT INTO verification_fixture.bookings (tenant, booking_id, seats)
VALUES (current_user, 105, 1);
UPDATE verification_fixture.bookings SET client_note = 'fixture-v2' WHERE booking_id = 102;
RESET ROLE;
