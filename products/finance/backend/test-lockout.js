import request from 'supertest';
import app from './src/app.js';
import sequelize from './src/config/db.js';
import { User, Tenant } from './src/models/associations.js';

async function testLockout() {
  await sequelize.sync();

  const user = await User.findOne({ where: { role: 'Admin' } });
  if (!user) {
    console.log("No user found.");
    process.exit(0);
  }

  // Reset any existing lockout
  user.failedLoginAttempts = 0;
  user.lockedUntil = null;
  await user.save();

  console.log(`Testing lockout for user: ${user.email}`);

  for (let i = 1; i <= 5; i++) {
    const res = await request(app)
      .post('/api/auth/login')
      .send({ email: user.email, password: 'wrongpassword' });
    
    console.log(`Attempt ${i}: Status ${res.status} - ${res.body.message}`);
  }

  // 6th attempt should be locked
  const lockedRes = await request(app)
    .post('/api/auth/login')
    .send({ email: user.email, password: 'wrongpassword' });

  console.log(`Attempt 6: Status ${lockedRes.status} - ${lockedRes.body.message}`);

  if (lockedRes.status === 423) {
    console.log('SUCCESS: Lockout is working!');
  } else {
    console.log('FAILED: Lockout is not working!');
  }

  process.exit(0);
}

testLockout().catch(console.error);
