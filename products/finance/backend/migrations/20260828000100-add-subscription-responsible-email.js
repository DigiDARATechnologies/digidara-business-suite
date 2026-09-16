const tableExists = async (queryInterface, tableName) => (await queryInterface.showAllTables()).map(String).some((name) => name.toLowerCase() === tableName.toLowerCase());

export const up = async (queryInterface, DataTypes) => {
  if (!(await tableExists(queryInterface, 'Subscriptions'))) return;
  const columns = await queryInterface.describeTable('Subscriptions');
  if (!columns.responsibleEmail) {
    await queryInterface.addColumn('Subscriptions', 'responsibleEmail', { type: DataTypes.STRING(254), allowNull: true });
  }
};

export const down = async (queryInterface) => {
  if (!(await tableExists(queryInterface, 'Subscriptions'))) return;
  const columns = await queryInterface.describeTable('Subscriptions');
  if (columns.responsibleEmail) await queryInterface.removeColumn('Subscriptions', 'responsibleEmail');
};
