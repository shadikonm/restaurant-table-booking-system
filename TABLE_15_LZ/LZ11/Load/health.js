// НФТ-05: /health отвечает за p95 < 200 мс при 50 запросах в секунду (используется мониторингом).
import http from 'k6/http';
import { check } from 'k6';
const BASE = __ENV.BASE_URL || 'http://127.0.0.1:5001';
export const options = {
  scenarios: { rps: { executor: 'constant-arrival-rate', rate: 50, timeUnit: '1s', duration: '1m', preAllocatedVUs: 20 } },
  thresholds: { http_req_duration: ['p(95)<200'], http_req_failed: ['rate<0.01'] },
};
export default function () { check(http.get(`${BASE}/health`), { '200': (r) => r.status === 200 }); }
