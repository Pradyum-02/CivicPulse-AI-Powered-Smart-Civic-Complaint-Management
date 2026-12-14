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
