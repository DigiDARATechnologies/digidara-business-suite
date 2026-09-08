import bcrypt from 'bcryptjs';
import User from '../models/User.js';

const seedDefaultAdmin = async () => {
  const username = String(process.env.DEFAULT_ADMIN_USERNAME || '').trim();
  const email = String(process.env.DEFAULT_ADMIN_EMAIL || '').trim().toLowerCase();
  const password = String(process.env.DEFAULT_ADMIN_PASSWORD || '');

  if (!username || !email || !password) {
    console.log('Default admin seeding skipped; explicit admin credentials are not configured');
    return;
  }
  if (password.length < 12) {
    throw new Error('DEFAULT_ADMIN_PASSWORD must be at least 12 characters.');
  }

  const existingAdmin = await User.findOne({ where: { email } });
  const salt = await bcrypt.genSalt(10);
  const hashedPassword = await bcrypt.hash(password, salt);

  if (existingAdmin) {
    const passwordMatches = await bcrypt.compare(password, existingAdmin.password);

    if (!passwordMatches || existingAdmin.role !== 'Admin' || existingAdmin.username !== username) {
      await existingAdmin.update({
        username,
        password: passwordMatches ? existingAdmin.password : hashedPassword,
        role: 'Admin',
      });
      console.log('Default admin user verified');
    }

    return;
  }

  await User.create({
    username,
    email,
    password: hashedPassword,
    role: 'Admin',
  });

  console.log('Default admin user created');
};

export default seedDefaultAdmin;
