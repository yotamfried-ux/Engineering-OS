SET ROLE fixture_tenant_a;

DO $tenant_a$
DECLARE
    changed integer;
BEGIN
    IF ARRAY(SELECT booking_id FROM verification_fixture.bookings ORDER BY booking_id) <> ARRAY[101] THEN
        RAISE EXCEPTION 'tenant_a_visible_rows';
    END IF;
    UPDATE verification_fixture.bookings SET seats = 9 WHERE booking_id = 201;
    GET DIAGNOSTICS changed = ROW_COUNT;
    IF changed <> 0 THEN
        RAISE EXCEPTION 'cross_tenant_update';
    END IF;
    DELETE FROM verification_fixture.bookings WHERE booking_id = 201;
    GET DIAGNOSTICS changed = ROW_COUNT;
    IF changed <> 0 THEN
        RAISE EXCEPTION 'cross_tenant_delete';
    END IF;

    INSERT INTO verification_fixture.bookings VALUES (current_user, 102, 1);
    UPDATE verification_fixture.bookings SET seats = 4 WHERE booking_id = 102;
    GET DIAGNOSTICS changed = ROW_COUNT;
    IF changed <> 1 THEN
        RAISE EXCEPTION 'own_update';
    END IF;
    BEGIN
        INSERT INTO verification_fixture.bookings VALUES ('fixture_tenant_b', 202, 1);
        RAISE EXCEPTION 'cross_tenant_insert_was_allowed';
    EXCEPTION WHEN insufficient_privilege THEN
        NULL;
    END;
    BEGIN
        UPDATE verification_fixture.bookings SET tenant = 'fixture_tenant_b' WHERE booking_id = 102;
        RAISE EXCEPTION 'tenant_transfer_was_allowed';
    EXCEPTION WHEN insufficient_privilege THEN
        NULL;
    END;
    BEGIN
        INSERT INTO verification_fixture.bookings VALUES (current_user, 102, 2);
        RAISE EXCEPTION 'duplicate_was_allowed';
    EXCEPTION WHEN unique_violation THEN
        NULL;
    END;
    BEGIN
        INSERT INTO verification_fixture.bookings VALUES (current_user, 103, 0);
        RAISE EXCEPTION 'zero_seats_was_allowed';
    EXCEPTION WHEN check_violation THEN
        NULL;
    END;
END;
$tenant_a$;

SET ROLE fixture_tenant_b;
DO $tenant_b$
BEGIN
    IF ARRAY(SELECT booking_id FROM verification_fixture.bookings ORDER BY booking_id) <> ARRAY[201] THEN
        RAISE EXCEPTION 'tenant_b_visible_rows';
    END IF;
END;
$tenant_b$;

RESET ROLE;
BEGIN;
SET LOCAL ROLE fixture_tenant_a;
INSERT INTO verification_fixture.bookings VALUES (current_user, 104, 1);
DO $rollback_watch$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM verification_fixture.bookings WHERE booking_id = 104) THEN
        RAISE EXCEPTION 'unobserved_transaction_write';
    END IF;
END;
$rollback_watch$;
ROLLBACK;

SELECT json_build_object('checks', ARRAY[
    'tenant_a_visibility', 'tenant_b_visibility', 'cross_tenant_update', 'cross_tenant_delete',
    'own_insert', 'own_update', 'cross_tenant_insert', 'tenant_transfer', 'unique_key',
    'positive_seats', 'transaction_write_observed', 'rollback_completed'
]);
