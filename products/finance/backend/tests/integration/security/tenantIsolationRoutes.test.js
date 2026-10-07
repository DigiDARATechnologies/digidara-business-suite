import assert from 'node:assert/strict';
import test from 'node:test';
import bcrypt from 'bcryptjs';
import app from '../../../src/app.js';
import generateToken from '../../../src/utils/generateToken.js';
import { hashToken, createSession } from '../../../src/services/auth/sessionService.js';
import {
  Client,
  CompanyProfile,
  Contract,
  Expense,
  Invoice,
  Notification,
  Project,
  Session,
  Student,
  Tenant,
  User,
} from '../../../src/models/associations.js';

const withServer = async (callback) => {
  const server = app.listen(0);
  try {
    await callback(`http://127.0.0.1:${server.address().port}`);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
};

const authorizedFetch = (baseUrl, token, path, options = {}) => fetch(`${baseUrl}${path}`, {
  ...options,
  headers: { Authorization: `Bearer ${token}`, ...(options.headers || {}) },
});

const assertNotAccessible = async (baseUrl, token, path, method = 'GET') => {
  const response = await authorizedFetch(baseUrl, token, path, { method });
  assert.ok([403, 404].includes(response.status), `${method} ${path} must not be accessible across tenants (received ${response.status})`);
};

test('tenant isolation: Tenant A cannot access Tenant B finance routes or tenant-scoped summaries', async () => {
  const suffix = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
  const password = await bcrypt.hash('TenantIsolation1!', 10);
  const created = { tenantIds: [], userIds: [] };

  try {
    const tenantA = await Tenant.create({ name: `Isolation A ${suffix}`, slug: `isolation-a-${suffix}` });
    const tenantB = await Tenant.create({ name: `Isolation B ${suffix}`, slug: `isolation-b-${suffix}` });
    created.tenantIds.push(tenantA.id, tenantB.id);

    const [userA, userB] = await Promise.all([
      User.create({ username: 'Tenant A Admin', email: `tenant-a-${suffix}@example.test`, password, tenantId: tenantA.id, role: 'Admin', status: 'Active' }),
      User.create({ username: 'Tenant B Admin', email: `tenant-b-${suffix}@example.test`, password, tenantId: tenantB.id, role: 'Admin', status: 'Active' }),
    ]);
    created.userIds.push(userA.id, userB.id);

    const issueToken = async (user) => {
      const session = await createSession(user.id, { ipAddress: '127.0.0.1', userAgent: 'tenant-isolation-test' });
      const token = generateToken(user.id, session.id);
      await session.update({ sessionTokenHash: hashToken(token) });
      return token;
    };
    const tokenA = await issueToken(userA);

    const clientB = await Client.create({ tenantId: tenantB.id, clientName: 'Tenant B Client', company: 'Tenant B Ltd', email: `client-b-${suffix}@example.test`, phone: '9999999999' });
    const studentB = await Student.create({ tenantId: tenantB.id, name: 'Tenant B Student', email: `student-b-${suffix}@example.test`, phone: '8888888888', course: 'Finance', fees: 1000 });
    const expenseB = await Expense.create({ tenantId: tenantB.id, category: 'Software', expenseType: 'Indirect', amount: 500, expenseDate: '2026-10-07' });
    const projectB = await Project.create({ tenantId: tenantB.id, clientId: clientB.id, projectName: 'Tenant B Project', startDate: '2026-10-01', status: 'Not Started' });
    const invoiceB = await Invoice.create({ tenantId: tenantB.id, invoiceNumber: `B-${suffix}`, invoiceCategory: 'BC', clientId: clientB.id, amount: 1000, subtotal: 1000, totalAmount: 1000, currency: 'INR', issueDate: '2026-10-01', dueDate: '2026-10-31', clientName: clientB.clientName, clientEmail: clientB.email });
    const contractB = await Contract.create({ tenantId: tenantB.id, clientId: clientB.id, projectId: projectB.id, contractNumber: `B-C-${suffix}`, title: 'Tenant B Contract', status: 'Draft' });
    const profileB = await CompanyProfile.create({ tenantId: tenantB.id, companyName: 'Tenant B Private Profile', email: `profile-b-${suffix}@example.test` });
    const notificationB = await Notification.create({ userId: userB.id, type: 'INVOICE_OVERDUE', title: 'Tenant B private notification', message: 'Tenant B only', isRead: false });

    await withServer(async (baseUrl) => {
      await Promise.all([
        assertNotAccessible(baseUrl, tokenA, `/api/clients/${clientB.id}`),
        assertNotAccessible(baseUrl, tokenA, `/api/students/${studentB.id}`),
        assertNotAccessible(baseUrl, tokenA, `/api/expenses/${expenseB.id}`),
        assertNotAccessible(baseUrl, tokenA, `/api/projects/${projectB.id}`),
        assertNotAccessible(baseUrl, tokenA, `/api/invoices/${invoiceB.id}`),
        assertNotAccessible(baseUrl, tokenA, `/api/contracts/${contractB.id}`),
        assertNotAccessible(baseUrl, tokenA, `/api/notifications/${notificationB.id}/read`, 'PATCH'),
      ]);

      await Promise.all([
        assertNotAccessible(baseUrl, tokenA, `/api/clients/${clientB.id}`, 'DELETE'),
        assertNotAccessible(baseUrl, tokenA, `/api/students/${studentB.id}`, 'DELETE'),
        assertNotAccessible(baseUrl, tokenA, `/api/expenses/${expenseB.id}`, 'DELETE'),
        assertNotAccessible(baseUrl, tokenA, `/api/projects/${projectB.id}`, 'DELETE'),
        assertNotAccessible(baseUrl, tokenA, `/api/invoices/${invoiceB.id}`, 'DELETE'),
        assertNotAccessible(baseUrl, tokenA, `/api/contracts/${contractB.id}`, 'DELETE'),
      ]);

      const [dashboardResponse, notificationsResponse, profileResponse] = await Promise.all([
        authorizedFetch(baseUrl, tokenA, '/api/reports/dashboard'),
        authorizedFetch(baseUrl, tokenA, '/api/notifications'),
        authorizedFetch(baseUrl, tokenA, '/api/settings/company-profile'),
      ]);
      assert.equal(dashboardResponse.status, 200);
      assert.deepEqual((await dashboardResponse.json()).data, { totalClients: 0, totalStudents: 0, totalInvoices: 0, totalExpenses: 0 });
      assert.equal(notificationsResponse.status, 200);
      assert.equal((await notificationsResponse.json()).notifications.length, 0);
      assert.equal(profileResponse.status, 200);
      assert.notEqual((await profileResponse.json()).companyName, profileB.companyName);
    });

    for (const row of [clientB, studentB, expenseB, projectB, invoiceB, contractB]) {
      await row.reload();
    }
  } finally {
    await Notification.destroy({ where: { userId: created.userIds } });
    await Session.destroy({ where: { userId: created.userIds } });
    await Contract.destroy({ where: { tenantId: created.tenantIds } });
    await Invoice.destroy({ where: { tenantId: created.tenantIds } });
    await Project.destroy({ where: { tenantId: created.tenantIds } });
    await Expense.destroy({ where: { tenantId: created.tenantIds } });
    await Student.destroy({ where: { tenantId: created.tenantIds } });
    await Client.destroy({ where: { tenantId: created.tenantIds } });
    await CompanyProfile.destroy({ where: { tenantId: created.tenantIds } });
    await User.destroy({ where: { id: created.userIds } });
    await Tenant.destroy({ where: { id: created.tenantIds } });
  }
});
