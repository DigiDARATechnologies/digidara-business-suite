import request from 'supertest';
import app from '../../../src/app.js';
import { sequelize } from '../../../src/config/db.js';
import { describe, it, before, after } from 'node:test';
import assert from 'node:assert';


describe('Audit logging on login', () => {
  let testEmail;
  before(async () => {
    await sequelize.authenticate();
    testEmail = `testuser${Date.now()}@example.com`;
    // Register a test user for login
    await request(app)
      .post('/api/auth/register')
      .send({
        email: testEmail,
        password: 'Password123!',
        username: `Test User ${Date.now()}`,
        organizationName: 'Test Org'
      })
      .expect(201);
  });

  after(async () => {
    await sequelize.close();
  });

  it('records AUTH_LOGIN_SUCCESS with tenantId', async () => {
    const loginRes = await request(app)
      .post('/api/auth/login')
      .send({ email: testEmail, password: 'Password123!' })
      .expect(200);

    const cookie = loginRes.headers['set-cookie']?.[0];
    assert.ok(cookie, 'An httpOnly session cookie should be set');
    assert.equal(loginRes.body.token, undefined, 'The session token must not be exposed in JSON');

    const auditRes = await request(app)
      .get('/api/audit?limit=5')
      .set('Cookie', cookie)
      .expect(200);

    const logs = auditRes.body;
    const loginLog = logs.find(l => l.action === 'AUTH_LOGIN_SUCCESS');
    assert.ok(loginLog, 'Login log should be defined');
    assert.ok(loginLog.tenantId, 'tenantId should be truthy');
    assert.strictEqual(String(loginLog.tenantId), String(loginRes.body.tenantId), 'tenantId should match');
  });
});
