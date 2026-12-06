import { expect, test } from '@playwright/test';
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const runtime = new URL('../../.runtime/', import.meta.url);
const env = readFileSync(new URL('local.env', runtime), 'utf8');
const password = env.match(/^DEMO_PASSWORD=(.+)$/m)?.[1]?.trim();

const files = new URL('qa/automation/chrome-local/', runtime);
mkdirSync(files, { recursive: true });

async function login(page, user) {
  const admin = user === 'demo-admin';
  await page.goto(admin ? '/admin/login' : '/login');
  await page.getByLabel(admin ? 'Administrator email or login ID' : 'Email or login ID').fill(user);
  await page.getByLabel('Password', { exact: true }).fill(password);
  await page.getByRole('button', { name: 'Sign in', exact: true }).click();
  await expect(page.getByRole('button', { name: 'Sign out' })).toBeVisible();
  const target = admin ? 'admin' : user === 'demo-citizen' ? 'citizen' : 'worker';
  await expect(page).toHaveURL(new RegExp(`/${target}#overview$`));
}

function image(after = false) {
  const name = after ? 'roads-after.jpg' : 'roads-before.jpg';
  return fileURLToPath(new URL('qa/automation/' + name, runtime));
}

async function loadedImage(locator) {
  await expect(locator).toBeVisible();
  await expect.poll(() => locator.evaluate((element) => element.complete && element.naturalWidth > 0)).toBe(true);
}

test('citizen reviews worker evidence while the administrator monitors progress', async ({ browser, baseURL }) => {
  const citizen = await browser.newPage({ baseURL });
  const worker = await browser.newPage({ baseURL });
  const admin = await browser.newPage({ baseURL });
  const title = `Automation Browser QA · Pothole ${Date.now()}`;
  await citizen.goto('/');
  await citizen.screenshot({ path: fileURLToPath(new URL('login.png', files)) });
  await login(citizen, 'demo-citizen');
  await citizen.getByRole('button', { name: 'Report a New Issue' }).click();
  await citizen.getByLabel('Issue photo', { exact: true }).setInputFiles(image());
  await loadedImage(citizen.getByAltText('Issue photo preview'));
  await citizen.getByRole('button', { name: 'Suggest a category' }).click();
  await expect(citizen.getByText(/Detected issue/)).toBeVisible();
  await citizen.getByLabel('Latitude', { exact: true }).fill('12.9512');
  await citizen.getByLabel('Longitude', { exact: true }).fill('77.5563');
  await citizen.getByLabel('Complaint title (optional)', { exact: true }).fill(title);
  await citizen.getByRole('combobox', { name: 'Issue Category', exact: true }).selectOption('pothole');
  const phone = citizen.getByLabel('Mobile Number', { exact: true });
  if (await phone.isEditable()) await phone.fill('5557770011');
  await expect(citizen.getByLabel('Description (optional)', { exact: true })).toHaveValue('');
  await citizen.getByRole('button', { name: 'Submit complaint' }).click();
  await expect(citizen.getByRole('heading', { name: title, exact: true })).toBeVisible();
  await expect(citizen.getByText('Demo Roads Worker', { exact: true })).toBeVisible();
  await loadedImage(citizen.getByAltText('Original complaint photo'));
  const id = new URL(citizen.url()).hash.split('/')[1];
  const tracked = await (await citizen.request.get(`/api/reports/${id}`)).json();
  const code = tracked.tracking_code;
  writeFileSync(new URL('registered.json', files), JSON.stringify({ id, code, title }));

  await login(worker, 'demo-roads');
  await worker.getByRole('link', { name: 'Complaints', exact: true }).click();
  await worker.getByRole('button', { name: new RegExp(title) }).click();
  await loadedImage(worker.getByAltText('Original complaint photo'));
  await expect(worker.getByRole('region', { name: 'Complaint location map' })).toBeVisible();
  await worker.getByRole('button', { name: 'Start work' }).click();
  await worker.getByLabel('Resolution photo', { exact: true }).setInputFiles(image());
  await loadedImage(worker.getByAltText('Resolution photo preview'));
  await worker.getByRole('button', { name: 'Submit repair evidence' }).click();
  await expect(worker.getByText('Pending citizen confirmation', { exact: true }).first()).toBeVisible();

  await login(admin, 'demo-admin');
  await expect(admin.getByRole('heading', { name: 'Complaint Trend' })).toBeVisible();
  await admin.screenshot({ path: fileURLToPath(new URL('admin-overview.png', files)) });
  await admin.getByRole('link', { name: 'Complaints', exact: true }).click();
  await expect(admin.getByRole('navigation', { name: 'Complaint pages' })).toContainText('Page 1');
  await admin.getByRole('button', { name: 'Next page' }).click();
  await expect(admin.getByRole('navigation', { name: 'Complaint pages' })).toContainText('Page 2');
  await admin.getByRole('button', { name: 'Previous page' }).click();
  await admin.getByLabel('Search complaints').fill(code);
  await admin.getByLabel('Filter by status').selectOption('pending_confirmation');
  await admin.getByRole('button', { name: new RegExp(title) }).click();
  await loadedImage(admin.getByAltText('Original complaint photo'));
  await loadedImage(admin.getByAltText('Resolution photo', { exact: true }));
  await admin.screenshot({ path: fileURLToPath(new URL('admin-review.png', files)) });
  await expect(admin.getByRole('button', { name: 'Approve Resolution' })).toHaveCount(0);
  await expect(admin.getByText('Pending citizen confirmation', { exact: true }).first()).toBeVisible();

  await citizen.reload();
  await expect(citizen.getByRole('button', { name: 'Confirm resolution' })).toBeVisible();
  await loadedImage(citizen.getByAltText('Resolution photo', { exact: true }));
  await citizen.getByRole('combobox', { name: 'Repair rating (optional)' }).selectOption('5');
  await citizen.getByRole('button', { name: 'Confirm resolution' }).click();
  await expect(citizen.getByText('Resolved', { exact: true }).first()).toBeVisible();
  await citizen.getByRole('link', { name: 'Track a complaint', exact: true }).click();
  await citizen.getByLabel('Tracking number', { exact: true }).fill(code);
  await citizen.getByRole('button', { name: 'Track Now', exact: true }).click();
  await expect(citizen.getByText('Resolved', { exact: true }).first()).toBeVisible();
  writeFileSync(new URL('registered.json', files), JSON.stringify({ id, code, status: 'resolved', title }));
});

test('mobile registration, navigation, map selection and tracking errors', async ({ browser, baseURL }) => {
  const context = await browser.newContext({ baseURL, viewport: { width: 390, height: 844 } });
  const page = await context.newPage();
  await page.goto('/register');
  await page.getByLabel('Full name').fill('Mobile QA Citizen');
  const loginId = `mobile-qa-${Date.now()}`;
  await page.getByLabel('Login ID').fill(loginId);
  await page.getByLabel('Password', { exact: true }).fill('MobileQA-2026!');
  await page.getByRole('button', { name: 'Create account' }).click();
  await expect(page.getByRole('heading', { name: /Good (Morning|Afternoon|Evening), Mobile!/ })).toBeVisible();
  await expect(page).toHaveURL(/\/citizen#overview$/);
  const profile = await (await page.request.get('/api/auth/me')).json();
  writeFileSync(new URL('mobile.json', files), JSON.stringify({ id: profile.id, loginId }));
  await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('link', { name: 'Report an issue' }).click();
  await page.getByRole('region', { name: 'Choose an issue location' }).click({ position: { x: 140, y: 70 } });
  await expect(page.getByLabel('Latitude', { exact: true })).not.toHaveValue('');
  await expect(page.getByLabel('Longitude', { exact: true })).not.toHaveValue('');
  await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390);
  await page.getByRole('button', { name: 'Open navigation' }).click();
  await page.getByRole('link', { name: 'Track a complaint' }).click();
  await page.getByLabel('Tracking number', { exact: true }).fill('CP-NOTFOUND');
  await page.getByRole('button', { name: 'Track Now', exact: true }).click();
  await expect(page.getByRole('alert')).toHaveText('Tracking code not found.');
  await context.close();
});

test('a worker cannot open the administrator or citizen workspaces', async ({ page }) => {
  await login(page, 'demo-roads');
  await expect(page.getByRole('heading', { name: 'Worker Dashboard' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Collection rounds' })).toHaveCount(0);
  await page.goto('/admin');
  await expect(page.getByRole('heading', { name: 'Administrator sign in' })).toBeVisible();
  expect((await page.request.get('/api/admin/metrics')).status()).toBe(403);
  await page.goto('/citizen');
  await expect(page.getByRole('heading', { name: 'Sign in to CivicPulse' })).toBeVisible();
});

test('guest reports without a session and confirms the repair using the private key', async ({ browser, baseURL }) => {
  const guest = await browser.newPage({ baseURL, viewport: { width: 390, height: 844 } });
  const worker = await browser.newPage({ baseURL });
  const admin = await browser.newPage({ baseURL });
  await guest.context().grantPermissions(['geolocation']);
  await guest.context().setGeolocation({ latitude: 12.9532, longitude: 77.5573 });
  await guest.goto('/');
  await guest.getByRole('link', { name: 'Report an Issue', exact: true }).click();
  await expect(guest.getByRole('heading', { name: 'Report as Guest' })).toBeVisible();
  await guest.getByLabel('Full name').fill('Automation Browser QA Guest');
  await guest.getByLabel('Mobile number').fill('+91 55512 34567');
  await guest.getByLabel('Issue photo', { exact: true }).setInputFiles(image());
  await guest.getByRole('button', { name: 'Suggest a category' }).click();
  await expect(guest.getByText(/Detected issue/)).toBeVisible();
  await guest.getByRole('button', { name: 'Use my location' }).click();
  await expect(guest.getByLabel('Latitude', { exact: true })).toHaveValue('12.953200');
  await guest.getByText(/Choose on map or enter coordinates/).click();
  await guest.getByLabel('Latitude', { exact: true }).fill('12.9534');
  await guest.getByRole('combobox', { name: 'Issue Category', exact: true }).selectOption('pothole');
  await expect(guest.getByLabel('Description (optional)', { exact: true })).toHaveValue('');
  const created = guest.waitForResponse((response) => response.url().endsWith('/api/guest/reports') && response.status() === 201);
  await guest.getByRole('button', { name: 'Submit Report' }).click();
  const { tracking_code: code, confirmation_key: key } = await (await created).json();
  writeFileSync(new URL('guest.json', files), JSON.stringify({ code }));
  await expect(guest.getByRole('heading', { name: 'Complaint submitted successfully.' })).toBeVisible();
  await expect(guest.getByText(code, { exact: true })).toBeVisible();
  await expect(guest.getByRole('button', { name: 'Copy tracking number' })).toBeVisible();
  await guest.getByRole('button', { name: 'Track complaint', exact: true }).click();
  await expect(guest.getByLabel('Tracking number', { exact: true })).toHaveValue(code);
  await guest.getByRole('button', { name: 'Track Now', exact: true }).click();
  await expect(guest.getByText('Public Works', { exact: true })).toBeVisible();

  await login(worker, 'demo-roads');
  await worker.getByRole('link', { name: 'Complaints', exact: true }).click();
  await worker.getByLabel('Search complaints').fill(code);
  await worker.getByRole('button', { name: /Pothole/ }).click();
  await worker.getByRole('button', { name: 'Start work' }).click();
  await worker.getByLabel('Resolution photo', { exact: true }).setInputFiles(image(true));
  await worker.getByRole('button', { name: 'Submit repair evidence' }).click();
  await expect(worker.getByText('Pending citizen confirmation', { exact: true }).first()).toBeVisible();

  await login(admin, 'demo-admin');
  await admin.getByRole('link', { name: 'Complaints', exact: true }).click();
  await admin.getByLabel('Search complaints').fill(code);
  await admin.getByRole('button', { name: /Pothole/ }).click();
  await expect(admin.getByText('Submitted by Guest', { exact: true }).first()).toBeVisible();
  await loadedImage(admin.getByAltText('Original complaint photo', { exact: true }));
  await loadedImage(admin.getByAltText('Resolution photo', { exact: true }));
  await expect(admin.getByRole('button', { name: 'Approve Resolution' })).toHaveCount(0);
  await expect(admin.getByText('Pending citizen confirmation', { exact: true }).first()).toBeVisible();
  await admin.getByRole('button', { name: 'Sign out' }).click();
  await expect(admin.getByRole('heading', { name: 'Administrator sign in' })).toBeVisible();

  await guest.getByRole('button', { name: 'Track Now', exact: true }).click();
  await expect(guest.getByRole('heading', { name: 'Review and confirm the repair' })).toBeVisible();
  await expect(guest.getByText('+91 55512 34567')).toHaveCount(0);
  await expect(guest.getByText('Automation Browser QA Guest')).toHaveCount(0);
  await guest.getByLabel('Private confirmation key').fill('x'.repeat(43));
  await guest.getByRole('button', { name: 'View photos' }).click();
  await expect(guest.getByRole('alert')).toContainText('confirmation key does not match');
  await guest.getByLabel('Private confirmation key').fill(key);
  await guest.getByRole('button', { name: 'View photos' }).click();
  await loadedImage(guest.getByAltText('Resolution photo', { exact: true }));
  await guest.getByRole('button', { name: 'Confirm resolution' }).click();
  await expect(guest.getByRole('status')).toContainText('Resolution confirmed.');
  await expect(guest.getByText('Resolved', { exact: true }).first()).toBeVisible();
  writeFileSync(new URL('guest.json', files), JSON.stringify({ code, status: 'resolved' }));
});

test('public homepage fits all requested viewport widths', async ({ page }) => {
  for (const width of [320, 375, 390, 414, 768, 1024, 1440]) {
    await page.setViewportSize({ width, height: 960 });
    await page.goto('/');
    await expect(page.getByRole('heading', { name: 'Your City. Your Voice.' })).toBeVisible();
    const report = page.locator('.public-hero').getByRole('link', { name: 'Report an Issue', exact: true });
    const track = page.locator('.public-hero').getByRole('link', { name: 'Track Complaint', exact: true });
    await expect(report).toBeVisible();
    await expect(track).toBeVisible();
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(width);
    const a = await report.boundingBox(), b = await track.boundingBox();
    expect(a.x + a.width <= b.x || b.x + b.width <= a.x || a.y + a.height <= b.y || b.y + b.height <= a.y).toBe(true);
    if (width === 390 || width === 1440) {
      await page.screenshot({ path: fileURLToPath(new URL(`home-${width}.png`, files)), fullPage: true });
    }
  }
  await page.getByRole('link', { name: 'Administrator sign in' }).click();
  await expect(page).toHaveURL(/\/admin\/login$/);
});

test('administrator creates and edits directory entries through the portal', async ({ page }) => {
  await login(page, 'demo-admin');
  const suffix = Date.now();
  const code = `qa_${suffix}`;
  const loginId = `qa-worker-${suffix}`;
  await page.getByRole('link', { name: 'Departments', exact: true }).click();
  await page.getByRole('button', { name: 'Add department' }).click();
  await page.getByLabel('Name', { exact: true }).fill('Synthetic Browser QA Department');
  await page.getByLabel('Department code', { exact: true }).fill(code);
  const newDepartment = page.waitForResponse((response) => response.url().endsWith('/api/admin/departments') && response.status() === 201);
  await page.getByRole('button', { name: 'Save changes' }).click();
  const department = await (await newDepartment).json();
  const capture = { departmentId: department.id, code, loginId };
  writeFileSync(new URL('directory.json', files), JSON.stringify(capture));
  await expect(page.getByText('Department saved.')).toBeVisible();
  await page.locator('.directory-row').filter({ hasText: code }).getByRole('button', { name: 'Edit Synthetic Browser QA Department' }).click();
  await page.getByLabel('Name', { exact: true }).fill('Updated Browser QA Department');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText('Updated Browser QA Department', { exact: true })).toBeVisible();
  await page.getByRole('link', { name: 'Workers', exact: true }).click();
  await page.getByRole('button', { name: 'Add worker' }).click();
  await page.getByLabel('Name', { exact: true }).fill('Synthetic Browser QA Worker');
  await page.getByLabel('Login ID', { exact: true }).fill(loginId);
  await page.getByLabel('Password', { exact: true }).fill('Synthetic-QA-Worker-2026!');
  await page.getByRole('combobox', { name: 'Department', exact: true }).selectOption(department.id);
  const newWorker = page.waitForResponse((response) => response.url().endsWith('/api/admin/workers') && response.status() === 201);
  await page.getByRole('button', { name: 'Save changes' }).click();
  const worker = await (await newWorker).json();
  writeFileSync(new URL('directory.json', files), JSON.stringify({ ...capture, workerId: worker.id }));
  await expect(page.getByText('Worker saved.')).toBeVisible();
  await page.locator('.directory-row').filter({ hasText: loginId }).getByRole('button', { name: 'Edit Synthetic Browser QA Worker' }).click();
  await page.getByLabel('Assignment capacity', { exact: true }).fill('3');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText(/0\/3 active/)).toBeVisible();
  await page.locator('.directory-row').filter({ hasText: loginId }).getByRole('button', { name: 'Edit Synthetic Browser QA Worker' }).click();
  await page.getByRole('button', { name: 'Close editor' }).click();
  await expect(page.getByRole('heading', { name: 'Edit worker' })).toHaveCount(0);
});
