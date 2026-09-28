export async function up(queryInterface, Sequelize) {
  const table = await queryInterface.describeTable('Payments');
  if (!table.idempotencyKey) await queryInterface.addColumn('Payments', 'idempotencyKey', { type: Sequelize.STRING(128), allowNull: true });
  if (!table.requestFingerprint) await queryInterface.addColumn('Payments', 'requestFingerprint', { type: Sequelize.STRING(64), allowNull: true });
  const columns = await queryInterface.describeTable('Payments');
  const indexes = await queryInterface.showIndex('Payments');
  // Tenant isolation is introduced later in the ordered migration history.
  // A clean database must therefore not reference tenantId at this point.
  if (columns.tenantId && !indexes.some((index) => index.name === 'payments_tenant_idempotency_key_uq')) {
    await queryInterface.addIndex('Payments', ['tenantId', 'idempotencyKey'], { name: 'payments_tenant_idempotency_key_uq', unique: true });
  }
}

export async function down(queryInterface) {
  const table = await queryInterface.describeTable('Payments');
  if (table.idempotencyKey) {
    await queryInterface.removeIndex('Payments', 'payments_tenant_idempotency_key_uq').catch(() => {});
    await queryInterface.removeColumn('Payments', 'requestFingerprint');
    await queryInterface.removeColumn('Payments', 'idempotencyKey');
  }
}
