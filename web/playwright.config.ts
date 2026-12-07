import { defineConfig, devices } from "@playwright/test";

const PORT = 3100;

export default defineConfig({
  testDir: "./tests/e2e",
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? "github" : "list",
  use: { baseURL: `http://localhost:${PORT}`, trace: "on-first-retry" },
  projects: [
    { name: "ordinateur", use: { ...devices["Desktop Chrome"] } },
    // Le site doit marcher sur téléphone (SPEC § 7) : on le teste dès le début.
    { name: "telephone", use: { ...devices["Pixel 7"] } },
  ],
  webServer: {
    // On teste la version de production (build + start), pas le serveur de dev.
    command: `npm run build && npm run start -- -p ${PORT}`,
    url: `http://localhost:${PORT}`,
    reuseExistingServer: !process.env.CI,
    timeout: 180_000,
  },
});
