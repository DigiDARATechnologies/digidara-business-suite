// Run against npm run dev with mocked API only. No real account or server writes.
// PLAYWRIGHT_MODULE may point to an externally installed Playwright package.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({ headless: true, ...(process.env.BROWSER_CHANNEL ? { channel: process.env.BROWSER_CHANNEL } : {}) });
  try {
    for (const role of ['admin', 'agent']) {
      const context = await browser.newContext();
      await context.addInitScript(role => {
        if (location.pathname === '/login') return;
        localStorage.setItem('digidara-token', 'test.only.token');
        localStorage.setItem('digidara-user', JSON.stringify({ full_name: 'Test User', email: 'test@example.invalid', workspace_slug: 'test-workspace', role_code: role }));
        localStorage.setItem('digidara-api-base-url', '/mock-api');
      }, role);
      let subscriptionRequests = 0;
      await context.route('**/mock-api/**', route => {
        const path = new URL(route.request().url()).pathname;
        let body = {};
        if (path.endsWith('/permissions/me')) body = { role, permissions: { customers: { view: true } } };
        else if (path.endsWith('/billing/subscription')) { subscriptionRequests++; body = { plan_code: 'pro' }; }
        else if (path.endsWith('/customers')) body = { items: [], total: 0 };
        else if (path.endsWith('/customers/fields')) body = [];
        else if (path.includes('notifications')) body = { notifications: [] };
        return route.fulfill({ json: body });
      });
      const page = await context.newPage();
      page.on('pageerror', error => { throw error; });
      await page.goto(process.env.TEST_URL || 'http://localhost:5173/customers');
      assert.equal(await page.locator('.topbar .profile-btn').count(), 0);
      assert.equal(await page.locator('.sidebar .nav-groups a[href="/billing"]').count(), 0);
      assert.equal(await page.locator('.sidebar .nav-groups a[href="/settings"]').count(), 0);
      let trigger = page.locator('.sidebar').getByRole('button', { name: 'Account menu', exact: true });
      await trigger.click();
      let menu = page.locator('.sidebar').getByRole('navigation', { name: 'Account', exact: true });
      await menu.waitFor();
      const desktopMenu = await menu.boundingBox();
      const desktopCard = await trigger.boundingBox();
      assert.ok(desktopMenu.y + desktopMenu.height <= desktopCard.y);
      assert.equal(await menu.getByRole('link', { name: 'Manage Plan' }).count(), role === 'admin' ? 1 : 0);
      assert.equal(await menu.getByRole('link', { name: 'Settings', exact: true }).count(), role === 'admin' ? 1 : 0);
      if (role === 'admin') await menu.getByText('pro plan', { exact: true }).waitFor();
      if (role === 'admin' && process.env.SCREENSHOT_PATH) await page.screenshot({ path: process.env.SCREENSHOT_PATH });
      await page.keyboard.press('Escape');
      assert.equal(await trigger.getAttribute('aria-expanded'), 'false');
      await trigger.click();
      await menu.getByRole('button', { name: 'Profile', exact: true }).click();
      const profile = page.getByRole('dialog', { name: 'Profile', exact: true });
      await profile.waitFor();
      assert.match(await profile.innerText(), /test@example.invalid/);
      await page.keyboard.press('Escape');
      await profile.waitFor({ state: 'hidden' });
      await trigger.click();
      await menu.getByRole('button', { name: 'Help', exact: true }).click();
      await page.getByRole('dialog', { name: 'Voice AI Help' }).waitFor();
      await page.getByRole('button', { name: 'Close', exact: true }).click();
      await trigger.click();
      await page.locator('.top-search').click();
      assert.equal(await trigger.getAttribute('aria-expanded'), 'false');
      await page.setViewportSize({ width: 390, height: 844 });
      await page.getByRole('button', { name: 'Open menu', exact: true }).click();
      trigger = page.locator('.mobile-drawer').getByRole('button', { name: 'Account menu', exact: true });
      menu = page.locator('.mobile-drawer').getByRole('navigation', { name: 'Account', exact: true });
      await trigger.click();
      await menu.waitFor();
      const box = await menu.boundingBox();
      assert.ok(box.x >= 0 && box.x + box.width <= 390);
      if (role === 'agent') assert.equal(subscriptionRequests, 0);
      await page.getByRole('button', { name: 'Log Out', exact: true }).click();
      await page.waitForURL('**/login');
      await context.close();
    }
    console.log('PASS: admin/agent menus, plan, profile, Help, Escape, outside click, mobile, logout');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
