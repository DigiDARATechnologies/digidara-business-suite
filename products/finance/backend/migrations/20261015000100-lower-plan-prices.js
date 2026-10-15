// migrations/20261015000100-lower-plan-prices.js
// Revised launch pricing (Oct 2026), INR per month excluding GST.
// Razorpay plan amounts cannot be edited: new RAZORPAY_PLAN_<SLUG> IDs must be
// created at these prices and set on the server before checkout reopens.
const PRICES = { starter: [199, 299], pro: [499, 699], premium: [999, 1499] };

export async function up(queryInterface) {
  for (const [slug, [price]] of Object.entries(PRICES)) {
    await queryInterface.sequelize.query('UPDATE SaaSPlans SET price = ?, updatedAt = NOW() WHERE slug = ?', { replacements: [price, slug] });
  }
}

export async function down(queryInterface) {
  for (const [slug, [, previous]] of Object.entries(PRICES)) {
    await queryInterface.sequelize.query('UPDATE SaaSPlans SET price = ?, updatedAt = NOW() WHERE slug = ?', { replacements: [previous, slug] });
  }
}
