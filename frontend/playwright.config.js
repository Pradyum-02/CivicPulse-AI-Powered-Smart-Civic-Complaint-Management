import { defineConfig } from '@playwright/test';
import { existsSync, readFileSync } from 'node:fs';

const state = new URL('../.runtime/servers.json', import.meta.url);
const running = existsSync(state) ? JSON.parse(readFileSync(state, 'utf8').replace(/^\uFEFF/, '')) : null;

export default defineConfig({
  testDir: './tests',
  timeout: 75000,
  workers: 1,
  use: {
    baseURL: process.env.CIVICPULSE_PLAYWRIGHT_URL || running?.FrontendUrl || 'http://localhost:5173',
    channel: 'chrome',
    actionTimeout: 12000,
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
});
