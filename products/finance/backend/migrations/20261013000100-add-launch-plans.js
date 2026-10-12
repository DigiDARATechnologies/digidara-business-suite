// migrations/20261013000100-add-launch-plans.js
// Approved launch pricing (Oct 2026): Starter / Pro / Premium in INR per month,
// excluding GST, with their FeatureEntitlements. Also adds
// TenantSubscriptions.pendingPlanId so checkout can remember which plan a
// Razorpay subscription is for until the "charged" webhook activates it.
const PLANS = [
  { slug: 'starter', name: 'Starter', price: 299, description: 'GST invoices, quotations and expenses for one user' },
  { slug: 'pro', name: 'Pro', price: 699, description: 'Inventory, e-invoice, payment links and reports for 3 users' },
  { slug: 'premium', name: 'Premium', price: 1499, description: 'Full accounting, multi-branch and CA access for 10 users' },
];

// null = unlimited. Keys match the existing Free-plan entitlements.
const LIMITS = {
  starter: { users: 1, students: 50, clients: null, invoices: null, payments: null, expenses: null, projects: 5, contracts: 5, finance_subscriptions: null, file_storage_mb: 1000 },
  pro: { users: 3, students: null, clients: null, invoices: null, payments: null, expenses: null, projects: null, contracts: null, finance_subscriptions: null, file_storage_mb: 5000 },
  premium: { users: 10, students: null, clients: null, invoices: null, payments: null, expenses: null, projects: null, contracts: null, finance_subscriptions: null, file_storage_mb: 20000 },
};
const SOFT = [
  { featureKey: 'ai_chatbot', softLimit: 1000, resetInterval: 'daily' },
  { featureKey: 'api_calls', softLimit: 5000, resetInterval: 'daily' },
];
const MONTHLY = new Set(['invoices', 'payments', 'expenses']);

const hasColumn = async (queryInterface, table, column) => Boolean((await queryInterface.describeTable(table))[column]);

export async function up(queryInterface, DataTypes) {
  if (!await hasColumn(queryInterface, 'TenantSubscriptions', 'pendingPlanId')) {
    await queryInterface.addColumn('TenantSubscriptions', 'pendingPlanId', { type: DataTypes.INTEGER, allowNull: true });
  }
  for (const plan of PLANS) {
    await queryInterface.sequelize.query(
      `INSERT INTO SaaSPlans (name, slug, description, price, currency, billingInterval, active, createdAt, updatedAt)
       VALUES (?, ?, ?, ?, 'INR', 'monthly', true, NOW(), NOW())
       ON DUPLICATE KEY UPDATE name = VALUES(name), description = VALUES(description), price = VALUES(price),
                               currency = 'INR', active = true, updatedAt = NOW()`,
      { replacements: [plan.name, plan.slug, plan.description, plan.price] },
    );
    const [[row]] = await queryInterface.sequelize.query('SELECT id FROM SaaSPlans WHERE slug = ? LIMIT 1', { replacements: [plan.slug] });
    const entries = [
      ...Object.entries(LIMITS[plan.slug]).map(([featureKey, hardLimit]) => ({
        featureKey, hardLimit, softLimit: null, resetInterval: MONTHLY.has(featureKey) ? 'monthly' : 'none',
      })),
      ...SOFT.map((s) => ({ ...s, hardLimit: null })),
    ];
    for (const e of entries) {
      await queryInterface.sequelize.query(
        `INSERT INTO FeatureEntitlements (planId, featureKey, hardLimit, softLimit, resetInterval, createdAt, updatedAt)
         VALUES (?, ?, ?, ?, ?, NOW(), NOW())
         ON DUPLICATE KEY UPDATE hardLimit = VALUES(hardLimit), softLimit = VALUES(softLimit),
                                 resetInterval = VALUES(resetInterval), updatedAt = NOW()`,
        { replacements: [row.id, e.featureKey, e.hardLimit, e.softLimit, e.resetInterval] },
      );
    }
  }
}

export async function down(queryInterface) {
  await queryInterface.sequelize.query("UPDATE SaaSPlans SET active = false WHERE slug IN ('starter', 'pro', 'premium')");
  if (await hasColumn(queryInterface, 'TenantSubscriptions', 'pendingPlanId')) {
    await queryInterface.removeColumn('TenantSubscriptions', 'pendingPlanId');
  }
}
