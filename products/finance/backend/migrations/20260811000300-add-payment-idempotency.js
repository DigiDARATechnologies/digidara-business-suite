export async function up(queryInterface, Sequelize) {
  const table = await queryInterface.describeTable('Payments');
  if (!table.idempotencyKey) await queryInterface.addColumn('Payments', 'idempotencyKey', { type: Sequelize.STRING(128), allowNull: true });
  if (!table.requestFingerprint) await queryInterface.addColumn('Payments', 'requestFingerprint', { type: Sequelize.STRING(64), allowNull: true });
  const indexes = await queryInterface.showIndex('Payments');
  if (!indexes.some((index) => index.name === 'payments_tenant_idempotency_key_uq')) await queryInterface.addIndex('Payments', ['tenantId', 'idempotencyKey'], { name: 'payments_tenant_idempotency_key_uq', unique: true });
}

export async function down(queryInterface) {
  const table = await queryInterface.describeTable('Payments');
  if (table.idempotencyKey) {
    await queryInterface.removeIndex('Payments', 'payments_tenant_idempotency_key_uq').catch(() => {});
    await queryInterface.removeColumn('Payments', 'requestFingerprint');
    await queryInterface.removeColumn('Payments', 'idempotencyKey');
  }
}
