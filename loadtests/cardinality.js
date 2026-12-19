import http from 'k6/http';
import { sleep } from 'k6';

export const options = { vus: 5, duration: '30s' };
const BASE = __ENV.BASE_URL || 'http://gateway:8000';

export default function () {
  http.get(`${BASE}/api/orders?limit=1&user_id=u-${__VU}-${__ITER}`);
  sleep(0.01);
}
