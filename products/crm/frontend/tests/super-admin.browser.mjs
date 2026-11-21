// Super Admin console browser check: lock screen, unlock, tabs, tenant table,
// detail drawer, manual lock and server-side expiry. Every API call is mocked.
// Run Vite on 127.0.0.1:5178, then: node tests/super-admin.browser.mjs
import { chromium } from "@playwright/test";
import assert from "node:assert/strict";

const ORIGIN = "http://127.0.0.1:5178";
const TOKEN = "unlock-token-1";
const user = {
  id: 1, name: "Company Login", email: "company@internal.example", role: "admin", login_id: "company",
  is_active: true, is_super_admin: true, permission_role: "admin", role_label: "Administrator",
  permissions: {}, tenant_id: 1, tenant: { id: 1, name: "DigiDARA", slug: "digidara", products: {} },
};
const paidRow = {
  id: 2, name: "Customer Co", slug: "customer-co", tenant_status: "active",
  owner: { id: 5, name: "Customer Owner", email: "owner@customer.example" }, plan_code: "growth",
  subscription_status: "active", payment_category: "paid", paid_total_paise: 299900, payments: 1,
  paid_at: "2026-11-10T10:00:00", subscription_started_at: "2026-11-10T10:00:00", period_end: "2026-12-10T10:00:00",
  users: 3, created_at: "2026-11-01T09:00:00", last_active: "2026-11-20T12:00:00", razorpay_subscription_status: null,
};
const trialRow = { ...paidRow, id: 3, name: "Trial Co", slug: "trial-co", plan_code: "premium", payment_category: "trial",
  paid_total_paise: 0, payments: 0, paid_at: null, owner: { id: 6, name: "Trial Owner", email: "owner@trial.example" } };

let unlocked = false;
let expireOnServer = false;
const seen = [];

function reply(route, status, body) {
  return route.fulfill({
    status, contentType: "application/json", body: JSON.stringify(body),
    headers: {
      "access-control-allow-origin": ORIGIN, "access-control-allow-credentials": "true",
      "access-control-allow-headers": "content-type,x-csrftoken,x-csrf-token,x-super-admin-unlock",
      "access-control-allow-methods": "GET,POST,PATCH,DELETE,OPTIONS",
    },
  });
}

const browser = await chromium.launch({ headless: true, channel: "chrome" });
try {
  const page = await browser.newPage({ viewport: { width: 1360, height: 900 } });
  page.on("pageerror", (error) => { throw error; });
  // A signed-in browser has recent session activity; without it the app logs out.
  await page.addInitScript(() => {
    localStorage.setItem("session_last_activity", String(Date.now()));
    localStorage.setItem("session_last_renewal", String(Date.now()));
  });
  await page.route((url) => url.port === "5002" && url.pathname.startsWith("/api/"), async (route) => {
    const request = route.request();
    if (request.method() === "OPTIONS") return reply(route, 204, {});
    const url = new URL(request.url());
    const path = url.pathname.replace(/^\/api/, "");
    const header = request.headers()["x-super-admin-unlock"];
    if (path.startsWith("/super-admin")) seen.push(`${request.method()} ${path}${url.search}`);
    if (path === "/auth/me") return reply(route, 200, user);
    if (path === "/super-admin/session") return reply(route, 200, { configured: true, unlocked: unlocked && header === TOKEN, unlock_minutes: 30 });
    if (path === "/super-admin/unlock") {
      const body = request.postDataJSON();
      if (body.username === "console" && body.password === "Right#Pass-2026") { unlocked = true; return reply(route, 200, { token: TOKEN, expires_in: 1800 }); }
      return reply(route, 400, { code: "super_admin_wrong_credentials", message: "Wrong Super Admin username or password." });
    }
    if (path === "/super-admin/lock") { unlocked = false; return reply(route, 200, { status: "locked" }); }
    if (path.startsWith("/super-admin/")) {
      if (header !== TOKEN || expireOnServer) return reply(route, 403, { code: "super_admin_locked", message: "Locked" });
      if (path === "/super-admin/overview") {
        return reply(route, 200, {
          totals: { tenants: 2, paid: 1, trial: 1, expired: 0, exempt: 0, suspended: 0, users: 6, deleted: 0 },
          revenue: { recorded_paise: 299900, recorded_payments: 1, note: "Only Razorpay Payment Page purchases store an amount." },
          new_tenants_by_month: [{ month: "2026-10", count: 0 }, { month: "2026-11", count: 2 }],
          plan_distribution: [{ plan_code: "growth", count: 1 }, { plan_code: "premium", count: 1 }],
          category_distribution: [], recently_paid: [paidRow],
        });
      }
      if (path === "/super-admin/tenant-list") {
        const status = url.searchParams.get("status");
        const items = status === "paid" ? [paidRow] : [paidRow, trialRow];
        return reply(route, 200, { items, page: 1, per_page: 20, total: items.length, pages: 1, plans: [{ code: "growth", name: "Growth" }] });
      }
      if (path === "/super-admin/tenants/2") {
        return reply(route, 200, {
          id: 2, name: "Customer Co", slug: "customer-co", tenant_status: "active", created_at: paidRow.created_at,
          plan_code: "growth", subscription_status: "active", current_period_end: paidRow.period_end, billing_exempt: false,
          extra_user_count: 0, limits: { users: 5, workflows: 10 }, usage: { users: 3, workflows: 1, sources: 2 },
          provider_usage: { period: "2026-11", total_charge_paise: 0, services: {} },
          emails: [{ id: 5, name: "Customer Owner", email: "owner@customer.example", role: "admin", is_active: true, email_verified: true, last_login: paidRow.last_active }],
          summary: paidRow,
          payment_page_purchases: [{ id: 1, status: "paid", plan_code: "growth", email: "owner@customer.example", amount_paise: 299900, razorpay_payment_id: "pay_TEST1", created_at: paidRow.paid_at, paid_at: paidRow.paid_at }],
          subscriptions: [], subscription_history: [],
        });
      }
      if (path === "/super-admin/tenants") return reply(route, 200, { plans: [], tenants: [], deleted_tenants: [] });
    }
    return reply(route, 200, {});
  });

  await page.goto(`${ORIGIN}/super-admin`);
  await page.getByRole("heading", { name: "Super Admin login" }).waitFor();
  assert.equal(seen.filter((call) => !call.includes("/session")).length, 0, "no data requested while locked");
  assert.equal(await page.getByText("Customer Co").count(), 0);

  await page.getByLabel("Super Admin username").fill("console");
  await page.getByLabel("Super Admin password", { exact: true }).fill("wrong");
  await page.getByRole("button", { name: /Unlock super admin/i }).click();
  await page.getByText("Wrong Super Admin username or password.").waitFor();

  await page.getByLabel("Super Admin password", { exact: true }).fill("Right#Pass-2026");
  await page.getByRole("button", { name: /Unlock super admin/i }).click();
  await page.getByText("Paid tenants").waitFor();
  await page.getByText("₹2,999", { exact: false }).first().waitFor();
  await page.getByRole("tab", { name: /Dashboard/ }).waitFor();
  await page.screenshot({ path: process.env.SHOT_DIR ? `${process.env.SHOT_DIR}/dashboard.png` : "super-admin-dashboard.png", fullPage: true });

  await page.getByRole("tab", { name: /Tenant Details/ }).click();
  await page.getByRole("cell", { name: /Trial Co/ }).waitFor();
  await page.getByLabel("Payment status").selectOption("paid");
  await page.waitForFunction(() => !document.body.innerText.includes("Trial Co"));
  assert.ok(seen.some((call) => call.includes("tenant-list") && call.includes("status=paid")));
  await page.getByRole("cell", { name: /Customer Co/ }).click();
  await page.getByRole("dialog").getByText("pay_TEST1", { exact: false }).waitFor();
  await page.screenshot({ path: process.env.SHOT_DIR ? `${process.env.SHOT_DIR}/tenant-drawer.png` : "super-admin-drawer.png" });
  await page.getByRole("button", { name: "Close drawer" }).click();

  await page.getByRole("tab", { name: /Manage tenants/ }).click();
  await page.getByText("Recycle Bin", { exact: false }).first().waitFor();

  // Refresh keeps the tab unlocked (token in sessionStorage), then Lock clears it.
  await page.reload();
  await page.getByRole("tab", { name: /Dashboard/ }).waitFor();
  await page.getByRole("button", { name: /^Lock$/ }).click();
  await page.getByRole("heading", { name: "Super Admin login" }).waitFor();
  assert.equal(await page.evaluate(() => sessionStorage.getItem("crm-super-admin-unlock")), null);

  // Server-side expiry returns the page to the lock screen.
  await page.getByLabel("Super Admin username").fill("console");
  await page.getByLabel("Super Admin password", { exact: true }).fill("Right#Pass-2026");
  await page.getByRole("button", { name: /Unlock super admin/i }).click();
  await page.getByRole("tab", { name: /Tenant Details/ }).click();
  expireOnServer = true;
  await page.getByLabel("Payment status").selectOption("trial");
  await page.getByText("Your Super Admin session ended", { exact: false }).waitFor();
  console.log("Super Admin browser check passed.");
} catch (error) {
  const pages = browser.contexts().flatMap((context) => context.pages());
  if (pages[0]) { console.log("URL:", pages[0].url()); console.log((await pages[0].evaluate(() => document.body.innerText)).slice(0, 800)); }
  throw error;
} finally {
  await browser.close();
}
