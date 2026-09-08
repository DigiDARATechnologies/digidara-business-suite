export async function up(queryInterface, Sequelize) {
  const table = await queryInterface.describeTable('Invoices');
  if (!table.clientId) {
    await queryInterface.addColumn('Invoices', 'clientId', {
      type: Sequelize.INTEGER,
      allowNull: true,
      references: { model: 'Clients', key: 'id' },
      onUpdate: 'CASCADE',
      onDelete: 'SET NULL',
    });
  }
  const indexes = await queryInterface.showIndex('Invoices');
  if (!indexes.some((index) => index.name === 'invoices_client_id_idx')) await queryInterface.addIndex('Invoices', ['clientId'], { name: 'invoices_client_id_idx' });
  if (queryInterface.getForeignKeyReferencesForTable && queryInterface.addConstraint) {
    const references = await queryInterface.getForeignKeyReferencesForTable('Invoices');
    if (!references.some((reference) => reference.columnName === 'clientId')) await queryInterface.addConstraint('Invoices', { fields: ['clientId'], type: 'foreign key', name: 'invoices_client_id_fk', references: { table: 'Clients', field: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' });
  }
}

export async function down(queryInterface) {
  const table = await queryInterface.describeTable('Invoices');
  if (table.clientId) {
    await queryInterface.removeIndex('Invoices', 'invoices_client_id_idx').catch(() => {});
    await queryInterface.removeColumn('Invoices', 'clientId');
  }
}
