export const up = async (queryInterface, Sequelize) => {
  const tablesToUpdate = [
    { table: 'Clients', column: 'amount' },
    { table: 'Expenses', column: 'amount' },
    { table: 'Students', column: 'fees' },
    { table: 'SaaSPlans', column: 'price' }
  ];

  for (const { table, column } of tablesToUpdate) {
    const tableExists = await queryInterface.tableExists(table);
    if (!tableExists) continue;

    const tableDesc = await queryInterface.describeTable(table);
    if (!tableDesc[column]) continue;

    await queryInterface.changeColumn(table, column, {
      type: Sequelize.DECIMAL(12, 2),
      allowNull: tableDesc[column].allowNull
    });
  }
};

export const down = async (queryInterface, Sequelize) => {
  const tablesToUpdate = [
    { table: 'Clients', column: 'amount' },
    { table: 'Expenses', column: 'amount' },
    { table: 'Students', column: 'fees' },
    { table: 'SaaSPlans', column: 'price' }
  ];

  for (const { table, column } of tablesToUpdate) {
    const tableExists = await queryInterface.tableExists(table);
    if (!tableExists) continue;

    const tableDesc = await queryInterface.describeTable(table);
    if (!tableDesc[column]) continue;

    await queryInterface.changeColumn(table, column, {
      type: Sequelize.DECIMAL(10, 2),
      allowNull: tableDesc[column].allowNull
    });
  }
};
