-- DRAFT: only disposable synthetic DB, independently admitted read-only observer.
BEGIN READ ONLY;
SET LOCAL TIME ZONE 'UTC';
SELECT jsonb_build_object(
  'transaction_read_only', current_setting('transaction_read_only'),
  'appointments', COALESCE(jsonb_agg(jsonb_build_object(
    'id', a.id, 'business_id', a.business_id, 'resource_id', a.resource_id,
    'service_id', a.service_id, 'customer_id', a.customer_id,
    'starts_at', CASE WHEN date_trunc('second', a.starts_at) = a.starts_at THEN to_char(a.starts_at, 'YYYY-MM-DD"T"HH24:MI:SS"Z"') ELSE to_char(a.starts_at, 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') END,
    'ends_at', CASE WHEN date_trunc('second', a.ends_at) = a.ends_at THEN to_char(a.ends_at, 'YYYY-MM-DD"T"HH24:MI:SS"Z"') ELSE to_char(a.ends_at, 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') END,
    'blocked_until', CASE WHEN date_trunc('second', a.blocked_until) = a.blocked_until THEN to_char(a.blocked_until, 'YYYY-MM-DD"T"HH24:MI:SS"Z"') ELSE to_char(a.blocked_until, 'YYYY-MM-DD"T"HH24:MI:SS.US"Z"') END,
    'status', a.status, 'price_cents', a.price_cents, 'currency', a.currency
  ) ORDER BY a.id), '[]'::jsonb)
) FROM public.appointments a;
COMMIT;
