import Tenant from '../backend/src/models/Tenant.js';
import User from '../backend/src/models/User.js';
import dotenv from '../backend/node_modules/dotenv/lib/main.js';

dotenv.config({ path: '../backend/.env' });

const run = async () => {
  try {
    const tenantCount = await Tenant.count();
    const defaultAdminEmail = process.env.DEFAULT_ADMIN_EMAIL?.toLowerCase();
    const adminCount = await User.count({ where: { email: defaultAdminEmail, role: 'Admin' } });
    const defaultTenant = await Tenant.findOne({ where: { slug: 'digidara-default' } });
    const admin = await User.findOne({ where: { email: defaultAdminEmail } });
    console.log('Tenant count:', tenantCount);
    console.log('Default admin count (by email):', adminCount);
    console.log('Default tenant:', defaultTenant ? defaultTenant.toJSON() : null);
    console.log('Admin tenantId:', admin ? admin.tenantId : null);
  } catch (err) {
    console.error('Verification script error:', err);
    process.exit(1);
  }
};

run();
