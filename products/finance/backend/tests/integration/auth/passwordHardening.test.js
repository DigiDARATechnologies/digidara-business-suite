import request from 'supertest';
import app from '../../../src/app.js';
import { sequelize } from '../../../src/config/db.js';
import { describe, it, before, after } from 'node:test';
import assert from 'node:assert';

const generateEmail = () => `pwtest${Date.now()}@example.com`;

describe('Password hardening', () => {
  before(async () => {
    await sequelize.authenticate();
  });

  after(async () => {
    await sequelize.close();
  });

  it('rejects common passwords on registration', async () => {
    const res = await request(app)
      .post('/api/auth/register')
      .send({
        email: generateEmail(),
        password: 'password', // common password
        username: 'CommonPwdUser',
        organizationName: 'TestOrg'
      })
      .expect(400);
    assert.ok(res.body.message && res.body.message.toLowerCase().includes('common'), 'Should reject common passwords');
  });

  it('rejects passwords longer than 72 characters on registration', async () => {
    const longPwd = 'a'.repeat(73);
    const res = await request(app)
      .post('/api/auth/register')
      .send({
        email: generateEmail(),
        password: longPwd,
        username: 'LongPwdUser',
        organizationName: 'TestOrg'
      })
      .expect(400);
    assert.ok(res.body.message && res.body.message.toLowerCase().includes('72'), 'Should enforce max length 72');
  });

  it('rejects passwords longer than 72 characters on login', async () => {
    const email = generateEmail();
    const validPwd = 'ValidPwd1!';
    // Register a user with a valid password first
    await request(app)
      .post('/api/auth/register')
      .send({
        email,
        password: validPwd,
        username: 'LoginTestUser',
        organizationName: 'TestOrg'
      })
      .expect(201);
    // Attempt login with overly long password
    const longPwd = 'b'.repeat(73);
    const res = await request(app)
      .post('/api/auth/login')
      .send({ email, password: longPwd })
      .expect(400);
    assert.ok(res.body.message && res.body.message.toLowerCase().includes('72'), 'Login should enforce max length 72');
  });
});
