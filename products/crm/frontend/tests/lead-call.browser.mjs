// Run with Vite on 127.0.0.1:5178 and a local Playwright installation. No real API or calls.
import { chromium } from "@playwright/test";
import assert from "node:assert/strict";
const browser = await chromium.launch({ headless: true, channel: "chrome" });
try {
  const page = await browser.newPage();
  let active = true;
  let down = false;
  const call = { id: "mock-call", lead_id: 1, staff_name: "Assigned staff", lead_name: "Lead", status: "ringing_staff", active: true };
  await page.route("**:5002/api/**", async (route) => {
    if (down) return route.abort();
    const request = route.request();
    return route.fulfill({ status: 200, headers: {
      "access-control-allow-origin": "http://127.0.0.1:5178", "access-control-allow-credentials": "true",
      "access-control-allow-headers": "content-type,x-csrftoken,x-csrf-token,idempotency-key",
      "access-control-allow-methods": "GET,POST,OPTIONS",
    }, contentType: "application/json", body: JSON.stringify(request.url().endsWith("/active") ? { call: active ? call : null } : { ...call, active, status: active ? "ringing_staff" : "completed" }) });
  });
  await page.goto("http://127.0.0.1:5178/tests/call-harness.html");
  await page.getByText("Ringing Assigned Staff", { exact: true }).waitFor();
  assert.equal(await page.getByRole("button", { name: "Close drawer" }).isDisabled(), true);
  await page.keyboard.press("Escape");
  assert.equal(await page.getByRole("dialog").count(), 1);
  await page.locator(".drawer-backdrop").dispatchEvent("click");
  assert.equal(await page.getByRole("dialog").count(), 1);
  await page.reload();
  await page.getByText("Ringing Assigned Staff", { exact: true }).waitFor();
  assert.equal(await page.getByRole("button", { name: "Close drawer" }).isDisabled(), true);
  down = true;
  await page.getByRole("alert").waitFor({ timeout: 15000 });
  assert.equal(await page.getByRole("button", { name: "Close drawer" }).isDisabled(), true);
  down = false; active = false;
  await page.getByText("Completed", { exact: true }).waitFor({ timeout: 15000 });
  assert.equal(await page.getByRole("button", { name: "Close drawer" }).isDisabled(), false);
  await page.getByRole("button", { name: "Close drawer" }).click();
  assert.equal(await page.getByRole("dialog").count(), 0);
  console.log("PASS: lock, Escape, backdrop, refresh, network loss, and confirmed completion unlock");
} finally { await browser.close(); }
