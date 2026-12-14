import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';

const api = __ENV.API_BASE_URL || 'http://127.0.0.1:8001';
const frontend = __ENV.FRONTEND_BASE_URL || 'http://127.0.0.1:5174';
const target = Number(__ENV.TARGET_VUS || 1);
const holdSeconds = Number(__ENV.HOLD_SECONDS || 60);
const beforePhoto = open('../../.runtime/qa/automation/roads-before.jpg', 'b');
const afterPhoto = open('../../.runtime/qa/automation/roads-after.jpg', 'b');
const analysisPhoto = open('../../.runtime/qa/automation/pothole-2.jpg', 'b');
const journeyCounter = new Counter('completed_user_journeys');
const reportJourneyCounter = new Counter('completed_report_resolution_journeys');
const aiJourneyCounter = new Counter('completed_ai_analysis_journeys');
const statusCounter = new Counter('response_status');
const aiLatency = new Trend('ai_endpoint_latency', true);
const reportLatency = new Trend('report_create_latency', true);
const resolutionLatency = new Trend('resolution_journey_latency', true);
const statusMetrics = Object.fromEntries(
  [200, 201, 204, 401, 403, 404, 409, 413, 422, 429, 500, 502, 503, 504]
    .map((status) => [status, new Counter(`response_status_${status}`)]),
);
const otherStatus = new Counter('response_status_other');
const reportUsers = Math.max(1, Math.floor(target / 100));

export const options = {
  stages: [
    { duration: __ENV.RAMP_SECONDS || '15s', target },
    { duration: __ENV.STEADY_SECONDS || '45s', target },
    { duration: __ENV.RAMP_SECONDS || '15s', target: 0 },
  ],
  summaryTrendStats: ['avg', 'min', 'med', 'max', 'p(50)', 'p(90)', 'p(95)', 'p(99)'],
  thresholds: {
    http_req_failed: [
      { threshold: 'rate<0.01', abortOnFail: true, delayAbortEval: '10s' },
    ],
    'http_req_duration{type:ordinary}': [
      { threshold: 'p(95)<2000', abortOnFail: true, delayAbortEval: '10s' },
    ],
  },
};

function record(response, operation) {
  statusCounter.add(1, { operation, status: String(response.status) });
  const statusMetric = statusMetrics[response.status];
  if (statusMetric) statusMetric.add(1);
  else otherStatus.add(1, { status: String(response.status) });
  check(response, {
    [`${operation} returned a successful response`]: (r) => r.status >= 200 && r.status < 400,
  });
  return response;
}

function login(loginId, password) {
  const response = http.post(`${api}/api/auth/login`,
    JSON.stringify({ login_id: loginId, password }),
    { headers: { 'Content-Type': 'application/json' }, tags: { type: 'setup', operation: 'login' } });
  const cookie = response.cookies.civicpulse_session?.[0]?.value;
  if (response.status !== 200 || !cookie) {
    throw new Error(`Local synthetic ${loginId} login failed with HTTP ${response.status}`);
  }
  return { id: response.json().id, cookie };
}

function applyCookie(token) {
  http.cookieJar().set(api, 'civicpulse_session', token, { path: '/' });
}

export function setup() {
  const password = __ENV.DEMO_PASSWORD;
  if (!password) throw new Error('DEMO_PASSWORD must come from the local QA profile.');
  const users = {
    citizen: login('demo-citizen', password),
    worker: login('demo-roads', password),
    admin: login('demo-admin', password),
  };
  applyCookie(users.admin.cookie);
  const reports = http.get(`${api}/api/admin/reports?q=CP-DEMO-001&page_size=1`, {
    tags: { type: 'setup', operation: 'fixture_lookup' },
  });
  if (reports.status !== 200 || !reports.json().items.length) {
    throw new Error('The isolated database demo report is missing.');
  }
  return { users, reportId: reports.json().items[0].id };
}

function reportJourney(data) {
  const started = Date.now();
  const latitude = (12.945 + (__VU * 0.0015)).toFixed(6);
  const title = `qa-load-${__ENV.RUN_ID}-vu-${__VU}`;
  applyCookie(data.users.citizen.cookie);
  const response = http.post(`${api}/api/reports`, {
    photo: http.file(beforePhoto, 'roads-before.jpg', 'image/jpeg'),
    latitude,
    longitude: '77.560000',
    category: 'pothole',
    title,
    description: 'Synthetic isolated load-test complaint.',
  }, { tags: { type: 'workflow', operation: 'complaint_create' }, timeout: '90s' });
  record(response, 'complaint_create');
  reportLatency.add(response.timings.duration);
  if (response.status !== 201) return;

  const created = response.json();
  const reportId = created.id;
  const detail = http.get(`${api}/api/reports/${reportId}`,
    { tags: { type: 'workflow', operation: 'complaint_detail' } });
  record(detail, 'complaint_detail');
  if (detail.status !== 200 || created.status !== 'assigned') return;

  applyCookie(data.users.worker.cookie);
  const start = http.post(`${api}/api/reports/${reportId}/actions/start`, '{}', {
    headers: { 'Content-Type': 'application/json' },
    tags: { type: 'workflow', operation: 'work_start' },
  });
  record(start, 'work_start');
  if (start.status !== 200) return;

  const proof = http.post(`${api}/api/reports/${reportId}/proof`, {
    photo: http.file(afterPhoto, 'roads-after.jpg', 'image/jpeg'),
    note: 'Synthetic load-test repair evidence.',
  }, { tags: { type: 'workflow', operation: 'repair_proof' }, timeout: '90s' });
  record(proof, 'repair_proof');
  if (proof.status !== 200) return;

  applyCookie(data.users.citizen.cookie);
  const review = http.get(`${api}/api/reports/${reportId}`,
    { tags: { type: 'workflow', operation: 'review_detail' } });
  record(review, 'review_detail');
  if (review.status !== 200 || !review.json().review_id) return;

  const confirm = http.post(`${api}/api/reports/${reportId}/actions/confirm`,
    JSON.stringify({ review_id: review.json().review_id, rating: 5 }),
    { headers: { 'Content-Type': 'application/json' },
      tags: { type: 'workflow', operation: 'resolution_confirm' } });
  record(confirm, 'resolution_confirm');
  if (confirm.status === 200) {
    resolutionLatency.add(Date.now() - started);
    reportJourneyCounter.add(1);
  }
}

export default function (data) {
  if (__ITER > 0) {
    sleep(holdSeconds);
    return;
  }

  const cohort = (__VU * 37) % 100;
  const think = 0.25 + ((__VU % 4) * 0.15);
  if (__VU <= reportUsers) reportJourney(data);

  if (cohort < 30) {
    record(http.get(frontend, { tags: { type: 'ordinary', operation: 'homepage' } }), 'homepage');
    sleep(think);
    record(http.get(`${api}/api/guest/catalog`,
      { tags: { type: 'ordinary', operation: 'catalog' } }), 'catalog');
  } else if (cohort < 55) {
    record(http.get(`${api}/api/track/CP-DEMO-001`,
      { tags: { type: 'ordinary', operation: 'tracking' } }), 'tracking');
    sleep(think);
    record(http.get(`${api}/api/guest/catalog`,
      { tags: { type: 'ordinary', operation: 'catalog' } }), 'catalog');
  } else if (cohort < 70) {
    applyCookie(data.users.citizen.cookie);
    record(http.get(`${api}/api/reports`,
      { tags: { type: 'ordinary', operation: 'citizen_dashboard' } }), 'citizen_dashboard');
  } else if (cohort < 80) {
    applyCookie(data.users.citizen.cookie);
    record(http.get(`${api}/api/auth/me`,
      { tags: { type: 'ordinary', operation: 'session' } }), 'session');
  } else if (cohort < 90) {
    applyCookie(data.users.worker.cookie);
    record(http.get(`${api}/api/reports`,
      { tags: { type: 'ordinary', operation: 'worker_queue' } }), 'worker_queue');
  } else if (cohort < 95) {
    applyCookie(data.users.admin.cookie);
    record(http.get(`${api}/api/admin/metrics`,
      { tags: { type: 'ordinary', operation: 'admin_metrics' } }), 'admin_metrics');
  } else {
    applyCookie(data.users.admin.cookie);
    const response = http.get(`${api}/api/admin/reports/${data.reportId}/eligible`,
      { tags: { type: 'ordinary', operation: 'assignment_eligibility' } });
    record(response, 'assignment_eligibility');
  }

  if (__VU === 1) {
    const ai = http.post(`${api}/api/guest/analysis`, {
      photo: http.file(analysisPhoto, 'pothole-2.jpg', 'image/jpeg'),
    }, { tags: { type: 'ai', operation: 'image_analysis' }, timeout: '90s' });
    record(ai, 'image_analysis');
    aiLatency.add(ai.timings.duration);
    if (ai.status === 200) aiJourneyCounter.add(1);
  }

  sleep(think);
  journeyCounter.add(1);
  sleep(holdSeconds);
}

export function teardown(data) {
  for (const user of Object.values(data.users)) {
    applyCookie(user.cookie);
    http.post(`${api}/api/auth/logout`, '{}', {
      headers: { 'Content-Type': 'application/json' },
      tags: { type: 'teardown', operation: 'logout' },
    });
  }
}
