const addIfMissing = async (queryInterface, tableName, columnName, definition) => {
  const table = await queryInterface.describeTable(tableName);
  if (!table[columnName]) await queryInterface.addColumn(tableName, columnName, definition);
};

export async function up(queryInterface, Sequelize) {
  await addIfMissing(queryInterface, 'Users', 'phone', { type: Sequelize.STRING, allowNull: true });
  await addIfMissing(queryInterface, 'Invoices', 'invoiceCategory', { type: Sequelize.ENUM('BB', 'BC', 'BE'), allowNull: false, defaultValue: 'BC' });
  await addIfMissing(queryInterface, 'Expenses', 'expenseType', { type: Sequelize.ENUM('Direct', 'Indirect'), allowNull: false, defaultValue: 'Indirect' });
}

export async function down(queryInterface) {
  for (const [tableName, columnName] of [['Expenses', 'expenseType'], ['Invoices', 'invoiceCategory'], ['Users', 'phone']]) {
    const table = await queryInterface.describeTable(tableName);
    if (table[columnName]) await queryInterface.removeColumn(tableName, columnName);
  }
}
