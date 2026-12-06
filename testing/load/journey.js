import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '15s', target: 1 },
    { duration: '30s', target: 5 },
    { duration: '30s', target: 10 },
    { duration: '30s', target: 25 },
    { duration: '30s', target: 50 },
  ],
};

const base = __ENV.CIVICPULSE_BASE_URL || 'http://127.0.0.1:8000';

export default function () {
  const roll = Math.random();
  let response;

  if (roll < 0.30) {
    response = http.get(`${base}/api/guest/catalog`);
  } else if (roll < 0.55) {
    response = http.get(`${base}/api/track/CP-NOTFOUND`);
  } else if (roll < 0.65) {
    response = http.post(`${base}/api/auth/login`,
      JSON.stringify({ login_id: 'demo-citizen', password: __ENV.DEMO_PASSWORD || '' }),
      { headers: { 'Content-Type': 'application/json' } });
  } else if (roll < 0.75) {
    response = http.get(`${base}/api/auth/me`);
  } else {
    response = http.get(`${base}/api/health`);
  }

  check(response, {
    'response is not a 5xx': (r) => r.status < 500,
  });
  sleep(1 + Math.random() * 3);
}
