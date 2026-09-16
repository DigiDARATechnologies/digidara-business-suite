// migrations/20260920000200-seed-free-plan-entitlements.js
export const up = async (queryInterface, DataTypes) => {
  // Find Free plan id
  const [[freePlan]] = await queryInterface.sequelize.query(
    "SELECT id FROM SaaSPlans WHERE slug = 'free' LIMIT 1;"
  );
  if (!freePlan) {
    throw new Error('Free SaaS plan not found. Seed cannot proceed.');
  }
  const planId = freePlan.id;
  const entitlements = [
    { featureKey: 'users', hardLimit: 5, softLimit: null, resetInterval: 'none' },
    { featureKey: 'students', hardLimit: 20, softLimit: null, resetInterval: 'none' },
    { featureKey: 'clients', hardLimit: 10, softLimit: null, resetInterval: 'none' },
    { featureKey: 'invoices', hardLimit: 50, softLimit: null, resetInterval: 'monthly' },
    { featureKey: 'payments', hardLimit: 100, softLimit: null, resetInterval: 'monthly' },
    { featureKey: 'expenses', hardLimit: 100, softLimit: null, resetInterval: 'monthly' },
    { featureKey: 'projects', hardLimit: 5, softLimit: null, resetInterval: 'none' },
    { featureKey: 'contracts', hardLimit: 5, softLimit: null, resetInterval: 'none' },
    { featureKey: 'finance_subscriptions', hardLimit: null, softLimit: null, resetInterval: 'none' },
    { featureKey: 'ai_chatbot', hardLimit: null, softLimit: 1000, resetInterval: 'daily' },
    { featureKey: 'file_storage_mb', hardLimit: 100, softLimit: null, resetInterval: 'none' },
    { featureKey: 'api_calls', hardLimit: null, softLimit: 5000, resetInterval: 'daily' },
  ];
  const rows = entitlements.map(e => ({
    planId,
    featureKey: e.featureKey,
    hardLimit: e.hardLimit,
    softLimit: e.softLimit,
    resetInterval: e.resetInterval,
    createdAt: new Date(),
    updatedAt: new Date(),
  }));
  // Insert ignore to be idempotent (MySQL specific)
  await queryInterface.bulkInsert('FeatureEntitlements', rows, { ignoreDuplicates: true });
};

export const down = async (queryInterface, DataTypes) => {
  await queryInterface.bulkDelete('FeatureEntitlements', {
    featureKey: [
      'users','students','clients','invoices','payments','expenses','projects','contracts','finance_subscriptions','ai_chatbot','file_storage_mb','api_calls'
    ]
  }, {});
};
