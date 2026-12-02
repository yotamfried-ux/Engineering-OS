'use strict';

function planningContract() {
  const token = /^[a-z0-9][a-z0-9_.-]{0,63}$/;
  const id = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/;
  const sha = /^[a-f0-9]{64}$/;
  const component = /^(?:\.|[A-Za-z0-9_-][A-Za-z0-9_.-]*(?:\/[A-Za-z0-9_-][A-Za-z0-9_.-]*)*)$/;
  const hasKeys = (value, fields) => value !== null && typeof value === 'object' && !Array.isArray(value) &&
    Object.keys(value).length === fields.length && fields.every((key) => Object.hasOwn(value, key));
  const acceptedTokens = (values) => Array.isArray(values) && values.length > 0 &&
    values.length === new Set(values).size && values.every((value) => typeof value === 'string' && token.test(value));
  function canonical(value, depth = 0) {
    if (depth > 12) throw new Error('Plan nesting limit');
    if (value === null || typeof value === 'boolean' || Number.isSafeInteger(value)) return JSON.stringify(value);
    if (typeof value === 'string' && /^[\x20-\x7E]*$/.test(value)) return JSON.stringify(value);
    if (Array.isArray(value)) return '[' + value.map((item) => canonical(item, depth + 1)).join(',') + ']';
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      return '{' + Object.keys(value).sort().map((key) =>
        canonical(key, depth + 1) + ':' + canonical(value[key], depth + 1)
      ).join(',') + '}';
    }
    throw new Error('Unsupported plan value');
  }
  function base64(value, max) {
    if (typeof value !== 'string' || !value.length || value.length > Math.ceil(max / 3) * 4 ||
        !/^[A-Za-z0-9+/]+={0,2}$/.test(value)) return null;
    const data = Buffer.from(value, 'base64');
    return data.length <= max && data.toString('base64') === value ? data : null;
  }
  function approvalText(request) {
    if (!hasKeys(request, ['request_id', 'approval', 'signature']) || typeof request.request_id !== 'string' ||
        !id.test(request.request_id)) return null;
    const payload = base64(request.approval, 128 * 1024);
    const signature = base64(request.signature, 64);
    if (payload === null || signature?.length !== 64) return null;
    const text = payload.toString('utf8');
    return Buffer.from(text, 'utf8').equals(payload) ? text : null;
  }
  function review(input, canonicalPlan, digest, approvalDigest) {
    const blocked = (reason) => ({ status: 'BLOCKED', reason, execution_authorized: false, release_authorized: false });
    if (approvalText(input.request) === null) return blocked('INVALID_REQUEST');
    if (approvalDigest !== input.expected.approval_sha256) return blocked('APPROVAL_DIGEST_MISMATCH');
    const transport = input.response;
    if (transport?.statusCode !== 200) return blocked('UPSTREAM_REJECTED');
    if (!hasKeys(transport.body, ['sha256', 'plan']) || typeof transport.body.sha256 !== 'string' ||
        !sha.test(transport.body.sha256) || canonicalPlan === null) return blocked('INVALID_RESPONSE');
    if (transport.body.sha256 !== digest) return blocked('PLAN_DIGEST_MISMATCH');
    const plan = transport.body.plan;
    if (!hasKeys(plan, ['schema_version', 'target', 'approval_ref', 'policy_version', 'policy_sha256',
      'profile', 'risk_tier', 'scope', 'checks', 'decision', 'execution_authorized', 'release_authorized',
      'inventory_sha256', 'discovery_version', 'approval_issuer', 'approval_sha256']) ||
      plan.schema_version !== 1 || plan.discovery_version !== 1 || typeof plan.inventory_sha256 !== 'string' ||
      !sha.test(plan.inventory_sha256) || typeof plan.policy_version !== 'string' || !token.test(plan.policy_version)) {
      return blocked('INVALID_PLAN');
    }
    if (plan.decision !== 'NO_GO' || plan.execution_authorized !== false || plan.release_authorized !== false) {
      return blocked('UNSAFE_PLAN');
    }
    const expected = input.expected;
    if (canonical(plan.target) !== canonical(expected.target) ||
        canonical(plan.scope) !== canonical(expected.scope) ||
        ['approval_ref', 'approval_issuer', 'approval_sha256', 'policy_sha256', 'profile', 'risk_tier'].some(
          (key) => plan[key] !== expected[key]
        )) return blocked('SCOPE_BINDING_MISMATCH');
    if (!Array.isArray(plan.checks) || !plan.checks.length || plan.checks.length > 8192) {
      return blocked('INVALID_CHECKS');
    }
    const checks = new Set();
    for (const check of plan.checks) {
      const fields = ['plan_check_id', 'check_id', 'component', 'status', 'mode', 'critical', 'required_evidence'];
      if (check?.mode === 'native') fields.push('adapter', 'adapter_sha256');
      if (!hasKeys(check, fields) || typeof check.component !== 'string' || !component.test(check.component) ||
          !Object.hasOwn(plan.scope, check.component) || typeof check.check_id !== 'string' || !token.test(check.check_id) ||
          check.plan_check_id !== check.component + ':' + check.check_id || checks.has(check.plan_check_id) ||
          check.status !== 'NOT_TESTED' || !['native', 'manual', 'external'].includes(check.mode) ||
          typeof check.critical !== 'boolean' || !acceptedTokens(check.required_evidence) ||
          (check.mode === 'native' && (typeof check.adapter !== 'string' || !token.test(check.adapter) ||
                                    typeof check.adapter_sha256 !== 'string' || !sha.test(check.adapter_sha256)))) {
        return blocked('INVALID_CHECKS');
      }
      checks.add(check.plan_check_id);
    }
    if (canonical([...checks].sort()) !== canonical(expected.check_ids)) return blocked('CHECK_SET_MISMATCH');
    return { status: 'DRAFT_VERIFIED', reason: 'RESEARCH_PLAN', checks: checks.size,
      execution_authorized: false, release_authorized: false };
  }
  function prepare(input) {
    const approval = approvalText(input.request);
    try {
      const text = canonical(input.response.body.plan);
      return { approval, plan: text.length <= 8 * 1024 * 1024 ? text : null };
    } catch {
      return { approval, plan: null };
    }
  }
  return { canonical, prepare, review };
}

module.exports = { planningContract };
