BEGIN;
ALTER TABLE verification_fixture.bookings DROP COLUMN client_note;
COMMIT;

SET ROLE fixture_tenant_a;
UPDATE verification_fixture.bookings SET seats = seats + 1 WHERE booking_id = 105;
RESET ROLE;
