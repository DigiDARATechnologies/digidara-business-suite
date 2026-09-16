// migrations/20260915001000-backfill-tenant-subscriptions.js
export const up = async (queryInterface, Sequelize) => {
  // Ensure Free plan exists idempotently without specifying id
  await queryInterface.sequelize.query(
    `INSERT IGNORE INTO \`SaaSPlans\` (name, slug, price, currency, billingInterval, active, createdAt, updatedAt)
     VALUES ('Free', 'free', 0, 'USD', 'monthly', true, NOW(), NOW());`
  );

  const [freePlanRows] = await queryInterface.sequelize.query(
    `SELECT id FROM \`SaaSPlans\` WHERE slug = 'free' LIMIT 1;`
  );
  const freePlanId = freePlanRows[0].id;

  // Get all tenant IDs
  const [tenantRows] = await queryInterface.sequelize.query(
    `SELECT id FROM \`Tenants\`;`
  );
  const subscriptions = tenantRows.map(t => ({
    tenantId: t.id,
    planId: freePlanId,
    status: 'ACTIVE',
    createdAt: new Date(),
    updatedAt: new Date()
  }));
  // Bulk insert ignoring duplicates (MySQL will use INSERT IGNORE)
  await queryInterface.bulkInsert('TenantSubscriptions', subscriptions, { ignoreDuplicates: true });
};

export const down = async (queryInterface) => {
  // Remove all SaaS subscriptions (but keep Free plan for safety)
  await queryInterface.bulkDelete('TenantSubscriptions', null, {});
};
