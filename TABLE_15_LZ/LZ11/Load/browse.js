// ЛЗ 11. k6: просмотр главной, меню и проверка свободных столов.
// НФТ-01: главная и API отвечают за p95 < 800 мс при 30 одновременных пользователях.
// НФТ-02: доля ошибок < 1 %.
// Запуск: k6 run tests/load/browse.js   (сервер: python src/app.py, порт 5001)
import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE = __ENV.BASE_URL || 'http://127.0.0.1:5001';
export const options = {
  vus: 30, duration: '3m',
  thresholds: {
    http_req_duration: ['p(95)<800'],   // НФТ-01
    http_req_failed: ['rate<0.01'],     // НФТ-02
  },
};
function futureDate() {
  const d = new Date(Date.now() + 3 * 86400000);
  return d.toISOString().slice(0, 10);
}
export default function () {
  check(http.get(`${BASE}/`), { 'главная 200': (r) => r.status === 200 });
  check(http.get(`${BASE}/api/menu`), { 'меню 200': (r) => r.status === 200 });
  check(http.get(`${BASE}/api/availability?date=${futureDate()}&time=19:00&guests=2`), { 'занятость 200': (r) => r.status === 200 });
  sleep(1);
}
