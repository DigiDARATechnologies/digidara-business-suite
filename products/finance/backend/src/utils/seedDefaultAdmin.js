import bcrypt from 'bcryptjs';
import User from '../models/User.js';
import Tenant, { TENANT_STATUSES } from '../models/Tenant.js';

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

  // Ensure default tenant exists (slug = "digidara-default")
  const [defaultTenant] = await Tenant.findOrCreate({
    where: { slug: 'digidara-default' },
    defaults: { name: 'DigiDARA Default', status: TENANT_STATUSES.ACTIVE, studentsModuleEnabled: true },
  });

  const existingAdmin = await User.findOne({ where: { email } });
  const salt = await bcrypt.genSalt(10);
  const hashedPassword = await bcrypt.hash(password, salt);

  if (existingAdmin) {
    const passwordMatches = await bcrypt.compare(password, existingAdmin.password);
    await existingAdmin.update({
      username,
      role: 'Admin',
      tenantId: defaultTenant.id,
      password: passwordMatches ? existingAdmin.password : hashedPassword,
    });
    console.log('Default admin user verified');
    return;
  }

  await User.create({
    username,
    email,
    password: hashedPassword,
    role: 'Admin',
    tenantId: defaultTenant.id,
  });
  console.log('Default admin user created');
};

export default seedDefaultAdmin;
