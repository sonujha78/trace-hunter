import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 5,
  duration: '20s',
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

const BASE = __ENV.BASE_URL || 'http://gateway:8000';

export default function () {
  const res = http.post(`${BASE}/api/orders?customer_id=${__VU}&amount=25`);
  check(res, { 'order paid': (r) => r.status === 200 });
  sleep(0.2);
}
