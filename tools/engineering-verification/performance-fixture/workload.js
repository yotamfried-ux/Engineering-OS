import http from 'k6/http';
import { check } from 'k6';
export const options = {
  scenarios: { bounded: { executor: 'per-vu-iterations', vus: 2, iterations: 10, maxDuration: '20s' } },
  thresholds: { http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<200'], checks: ['rate==1'] },
  summaryTrendStats: ['avg','med','p(95)','p(99)','max'],
  discardResponseBodies: true,
};
export default function () {
  const r = http.get('http://127.0.0.1:18765/fixture', {timeout:'2s', redirects:0});
  check(r, {'http 200': response => response.status === 200});
}
export function handleSummary(data) { return {'stdout': JSON.stringify(data)+'\n'}; }
