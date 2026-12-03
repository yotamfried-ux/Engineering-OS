SELECT json_build_object(
    'server_version_num', current_setting('server_version_num')::integer,
    'listen_addresses', current_setting('listen_addresses'),
    'row_security_enabled', c.relrowsecurity,
    'row_security_forced', c.relforcerowsecurity,
    'fixture_roles', (
        SELECT json_agg(json_build_array(rolname, rolsuper, rolbypassrls, rolcanlogin) ORDER BY rolname)
        FROM pg_catalog.pg_roles WHERE rolname IN ('fixture_tenant_a', 'fixture_tenant_b')
    ),
    'rows', (
        SELECT json_agg(json_build_array(tenant, booking_id, seats) ORDER BY tenant, booking_id)
        FROM verification_fixture.bookings
    )
)
FROM pg_catalog.pg_class AS c
WHERE c.oid = 'verification_fixture.bookings'::regclass;
