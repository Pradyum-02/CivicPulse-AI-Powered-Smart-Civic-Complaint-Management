import { expect, test } from '@playwright/test';
import { mkdirSync, writeFileSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const runtime = new URL('../../.runtime/', import.meta.url);
const env = readFileSync(new URL('local.env', runtime), 'utf8');
const password = env.match(/^DEMO_PASSWORD=(.+)$/m)?.[1]?.trim();

const files = new URL('qa/phase2/', runtime);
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

async function image(page, after = false) {
  const png = await page.evaluate((fixed) => {
    const canvas = document.createElement('canvas');
    canvas.width = 640;
    canvas.height = 440;
    const ctx = canvas.getContext('2d');
    ctx.fillStyle = fixed ? '#cce8d7' : '#d1e2eb';
    ctx.fillRect(0, 0, 640, 440);
    ctx.fillStyle = '#475951';
    ctx.fillRect(0, 220, 640, 220);
    ctx.fillStyle = '#f5e9c5';
    ctx.fillRect(0, 343, 640, 8);
    ctx.fillStyle = '#26372f';
    if (!fixed) { ctx.fillRect(185, 240, 220, 86); ctx.fillRect(440, 255, 75, 45); }
    ctx.font = '24px sans-serif';
    ctx.fillText(fixed ? 'Synthetic QA after repair' : 'Synthetic QA before repair', 24, 58);
    return canvas.toDataURL('image/png').split(',')[1];
  }, after);
  return { name: after ? 'qa-after.png' : 'qa-before.png', mimeType: 'image/png', buffer: Buffer.from(png, 'base64') };
}

async function loadedImage(locator) {
  await expect(locator).toBeVisible();
  await expect.poll(() => locator.evaluate((element) => element.complete && element.naturalWidth > 0)).toBe(true);
}

test('citizen, worker and administrator complete a complaint through the portals', async ({ browser, baseURL }) => {
  const citizen = await browser.newPage({ baseURL });
  const worker = await browser.newPage({ baseURL });
  const admin = await browser.newPage({ baseURL });
  const title = `Browser QA · Footpath obstruction ${Date.now()}`;
  await citizen.goto('/');
  await citizen.screenshot({ path: fileURLToPath(new URL('login.png', files)) });
  await login(citizen, 'demo-citizen');
  await citizen.getByRole('button', { name: 'Report an issue' }).click();
  await citizen.getByLabel('Issue photo', { exact: true }).setInputFiles(await image(citizen));
  await loadedImage(citizen.getByAltText('Issue photo preview'));
  await citizen.getByRole('button', { name: 'Suggest a category' }).click();
  await expect(citizen.getByText(/Model score/)).toBeVisible();
  await citizen.getByLabel('Latitude', { exact: true }).fill('12.9512');
  await citizen.getByLabel('Longitude', { exact: true }).fill('77.5563');
  await citizen.getByLabel('Complaint title', { exact: true }).fill(title);
  await citizen.getByRole('combobox', { name: 'Category', exact: true }).selectOption('garbage');
  await citizen.getByLabel('Description', { exact: true }).fill('This is a synthetic end-to-end verification complaint.');
  await citizen.getByRole('button', { name: 'Submit complaint' }).click();
  await expect(citizen.getByRole('heading', { name: title, exact: true })).toBeVisible();
  await expect(citizen.getByText('Demo Waste Worker', { exact: true })).toBeVisible();
  await loadedImage(citizen.getByAltText('Original complaint photo'));
  const id = new URL(citizen.url()).hash.split('/')[1];
  const tracked = await (await citizen.request.get(`/api/reports/${id}`)).json();
  const code = tracked.tracking_code;
  writeFileSync(new URL('registered.json', files), JSON.stringify({ id, code, title }));

  await login(worker, 'demo-waste');
  await worker.getByRole('link', { name: 'Complaints', exact: true }).click();
  await worker.getByRole('button', { name: new RegExp(title) }).click();
  await loadedImage(worker.getByAltText('Original complaint photo'));
  await expect(worker.getByRole('region', { name: 'Complaint location map' })).toBeVisible();
  await worker.getByRole('button', { name: 'Start work' }).click();
  await worker.getByLabel('Resolution photo', { exact: true }).setInputFiles(await image(worker, true));
  await loadedImage(worker.getByAltText('Resolution photo preview'));
  await worker.getByRole('button', { name: 'Submit for approval' }).click();
  await expect(worker.getByText('Pending approval', { exact: true }).first()).toBeVisible();

  await login(admin, 'demo-admin');
  await expect(admin.getByRole('heading', { name: 'Complaints by status' })).toBeVisible();
  await admin.screenshot({ path: fileURLToPath(new URL('admin-overview.png', files)) });
  await admin.getByRole('link', { name: 'Complaints', exact: true }).click();
  await expect(admin.getByRole('navigation', { name: 'Complaint pages' })).toContainText('Page 1');
  await admin.getByRole('button', { name: 'Next page' }).click();
  await expect(admin.getByRole('navigation', { name: 'Complaint pages' })).toContainText('Page 2');
  await admin.getByRole('button', { name: 'Previous page' }).click();
  await admin.getByLabel('Search complaints').fill(code);
  await admin.getByLabel('Filter by status').selectOption('pending_approval');
  await admin.getByRole('button', { name: new RegExp(title) }).click();
  await loadedImage(admin.getByAltText('Original complaint photo'));
  await loadedImage(admin.getByAltText('Resolution photo', { exact: true }));
  await admin.screenshot({ path: fileURLToPath(new URL('admin-review.png', files)) });
  await admin.getByRole('button', { name: 'Approve repair' }).click();
  await expect(admin.getByText('Pending citizen confirmation', { exact: true }).first()).toBeVisible();

  await citizen.reload();
  await expect(citizen.getByRole('button', { name: 'Confirm resolution' })).toBeVisible();
  await loadedImage(citizen.getByAltText('Resolution photo', { exact: true }));
  await citizen.getByRole('combobox', { name: 'Repair rating (optional)' }).selectOption('5');
  await citizen.getByRole('button', { name: 'Confirm resolution' }).click();
  await expect(citizen.getByText('Resolved', { exact: true }).first()).toBeVisible();
  await citizen.getByRole('link', { name: 'Track a complaint', exact: true }).click();
  await citizen.getByLabel('Tracking number').fill(code);
  await citizen.getByRole('button', { name: 'Track', exact: true }).click();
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
  await expect(page.getByRole('heading', { name: 'Welcome, Mobile' })).toBeVisible();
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
  await page.getByLabel('Tracking number').fill('CP-NOTFOUND');
  await page.getByRole('button', { name: 'Track', exact: true }).click();
  await expect(page.getByRole('alert')).toHaveText('Tracking code not found.');
  await context.close();
});

test('a worker cannot open the administrator or citizen workspaces', async ({ page }) => {
  await login(page, 'demo-roads');
  await expect(page.getByRole('heading', { name: 'Worker overview' })).toBeVisible();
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
  await expect(guest.getByRole('heading', { name: 'Report as a guest' })).toBeVisible();
  await guest.getByLabel('Full name').fill('Synthetic Browser Guest');
  await guest.getByLabel('Mobile number').fill('+91 55512 34567');
  await guest.getByLabel('Issue photo', { exact: true }).setInputFiles(await image(guest));
  await guest.getByRole('button', { name: 'Suggest a category' }).click();
  await expect(guest.getByText(/Model score/)).toBeVisible();
  await guest.getByRole('button', { name: 'Use my location' }).click();
  await expect(guest.getByLabel('Latitude', { exact: true })).toHaveValue('12.953200');
  await guest.getByLabel('Latitude', { exact: true }).fill('12.9534');
  await guest.getByRole('combobox', { name: 'Category', exact: true }).selectOption('garbage');
  await guest.getByLabel('Description (optional)', { exact: true }).fill('Synthetic Phase 2 guest browser verification.');
  const created = guest.waitForResponse((response) => response.url().endsWith('/api/guest/reports') && response.status() === 201);
  await guest.getByRole('button', { name: 'Submit complaint' }).click();
  const { tracking_code: code, confirmation_key: key } = await (await created).json();
  writeFileSync(new URL('guest.json', files), JSON.stringify({ code }));
  await expect(guest.getByRole('heading', { name: 'Complaint submitted successfully.' })).toBeVisible();
  await expect(guest.getByText(code, { exact: true })).toBeVisible();
  await expect(guest.getByRole('button', { name: 'Copy tracking number' })).toBeVisible();
  await guest.getByRole('button', { name: 'Track complaint', exact: true }).click();
  await expect(guest.getByLabel('Tracking number')).toHaveValue(code);
  await guest.getByRole('button', { name: 'Track', exact: true }).click();
  await expect(guest.getByText('Solid Waste Management', { exact: true })).toBeVisible();

  await login(worker, 'demo-waste');
  await worker.getByRole('link', { name: 'Complaints', exact: true }).click();
  await worker.getByLabel('Search complaints').fill(code);
  await worker.getByRole('button', { name: /Garbage or dumping/ }).click();
  await worker.getByRole('button', { name: 'Start work' }).click();
  await worker.getByLabel('Resolution photo', { exact: true }).setInputFiles(await image(worker, true));
  await worker.getByRole('button', { name: 'Submit for approval' }).click();
  await expect(worker.getByText('Pending approval', { exact: true }).first()).toBeVisible();

  await login(admin, 'demo-admin');
  await admin.getByRole('link', { name: 'Complaints', exact: true }).click();
  await admin.getByLabel('Search complaints').fill(code);
  await admin.getByRole('button', { name: /Garbage or dumping/ }).click();
  await expect(admin.getByText('Guest', { exact: true }).first()).toBeVisible();
  await loadedImage(admin.getByAltText('Original complaint photo', { exact: true }));
  await loadedImage(admin.getByAltText('Resolution photo', { exact: true }));
  await admin.getByRole('button', { name: 'Approve repair' }).click();
  await expect(admin.getByText('Pending citizen confirmation', { exact: true }).first()).toBeVisible();
  await admin.getByRole('button', { name: 'Sign out' }).click();
  await expect(admin.getByRole('heading', { name: 'Administrator sign in' })).toBeVisible();

  await guest.getByRole('button', { name: 'Track', exact: true }).click();
  await expect(guest.getByRole('heading', { name: 'Review and confirm the repair' })).toBeVisible();
  await expect(guest.getByText('+91 55512 34567')).toHaveCount(0);
  await expect(guest.getByText('Synthetic Browser Guest')).toHaveCount(0);
  await guest.getByLabel('Private confirmation key').fill('x'.repeat(43));
  await guest.getByRole('button', { name: 'Confirm resolution' }).click();
  await expect(guest.getByRole('alert')).toContainText('confirmation key does not match');
  await guest.getByLabel('Private confirmation key').fill(key);
  await guest.getByRole('button', { name: 'Review repair photos' }).click();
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
    const report = page.getByRole('link', { name: 'Report an Issue', exact: true });
    const track = page.getByRole('link', { name: 'Track Complaint', exact: true }).first();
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
  await page.getByRole('button', { name: 'Edit Synthetic Browser QA Department' }).click();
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
  await page.getByRole('button', { name: 'Edit Synthetic Browser QA Worker' }).click();
  await page.getByLabel('Assignment capacity', { exact: true }).fill('3');
  await page.getByRole('button', { name: 'Save changes' }).click();
  await expect(page.getByText(/0\/3 active/)).toBeVisible();
  await page.getByRole('button', { name: 'Edit Synthetic Browser QA Worker' }).click();
  await page.getByRole('button', { name: 'Close editor' }).click();
  await expect(page.getByRole('heading', { name: 'Edit worker' })).toHaveCount(0);
});
