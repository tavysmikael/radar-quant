import { defineConfig } from '@playwright/test';

const externalUrl = process.env.RADAR_E2E_URL;
export default defineConfig({
  testDir: './tests',
  use: { baseURL: externalUrl ?? 'http://127.0.0.1:5173' },
  webServer: externalUrl ? undefined : {
    command: 'npm run dev -- --host 127.0.0.1 --strictPort',
    url: 'http://127.0.0.1:5173',
    reuseExistingServer: false,
  },
});
