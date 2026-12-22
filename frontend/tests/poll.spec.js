import { readFileSync } from 'node:fs';
import { expect, test } from '@playwright/test';

test('hidden tabs stop polling and resume without overlapping requests', async ({ page }) => {
  const source = readFileSync(new URL('../src/services/poll.js', import.meta.url), 'base64');
  await page.clock.install();
  await page.evaluate(async moduleUrl => {
    const { pollVisible } = await import(moduleUrl);
    window.calls = 0;
    window.hide = hidden => {
      Object.defineProperty(document, 'hidden', { configurable: true, value: hidden });
      document.dispatchEvent(new Event('visibilitychange'));
    };
    window.hide(true);
    window.stopPoll = pollVisible(async () => {
      window.calls++;
      await new Promise(resolve => { window.releasePoll = resolve; });
    }, 10000);
  }, 'data:text/javascript;base64,' + source);
  const calls = () => page.evaluate(() => window.calls);
  await page.clock.fastForward(60000);
  expect(await calls()).toBe(0);
  await page.evaluate(() => window.hide(false));
  await page.clock.fastForward(30000);
  expect(await calls()).toBe(1);
  await page.evaluate(() => window.releasePoll());
  await page.clock.fastForward(10001);
  expect(await calls()).toBe(2);
  await page.evaluate(() => { window.stopPoll(); window.releasePoll(); window.hide(false); });
  await page.clock.fastForward(30000);
  expect(await calls()).toBe(2);
});

test('focus reuses a pending session check and refreshes after it completes', async ({ page }) => {
  let calls = 0;
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  await page.route('**/api/auth/me', async route => {
    calls++;
    await pending;
    await route.fulfill({ status: 401, json: { detail: 'No session' } });
  });
  await page.goto('/', { waitUntil: 'domcontentloaded' });
  await expect.poll(() => calls).toBe(1);
  await page.evaluate(() => {
    window.dispatchEvent(new Event('focus'));
    window.dispatchEvent(new Event('focus'));
  });
  release();
  await expect(page.locator('main').first()).toBeVisible();
  expect(calls).toBe(1);
  await page.evaluate(() => window.dispatchEvent(new Event('focus')));
  await expect.poll(() => calls).toBe(2);
});

test('unattended dashboards slow down and input refreshes immediately', async ({ page }) => {
  const source = readFileSync(new URL('../src/services/poll.js', import.meta.url), 'base64');
  await page.clock.install();
  await page.evaluate(async url => {
    const { pollVisible } = await import(url);
    window.calls = 0;
    window.stopPoll = pollVisible(async () => { window.calls++; }, 30000);
  }, 'data:text/javascript;base64,' + source);
  await page.clock.runFor(180000);
  expect(await page.evaluate(() => window.calls)).toBe(5);
  await page.keyboard.press('Enter');
  expect(await page.evaluate(() => window.calls)).toBe(6);
  await page.evaluate(() => window.stopPoll());
});
