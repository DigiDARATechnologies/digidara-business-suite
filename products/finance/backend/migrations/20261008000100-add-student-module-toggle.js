const hasColumn = async (queryInterface, table, column) => {
  const definition = await queryInterface.describeTable(table);
  return Boolean(definition[column]);
};

export async function up(queryInterface, Sequelize) {
  if (!await hasColumn(queryInterface, 'Tenants', 'studentsModuleEnabled')) {
    await queryInterface.addColumn('Tenants', 'studentsModuleEnabled', {
      type: Sequelize.BOOLEAN,
      allowNull: false,
      defaultValue: false,
    });
  }

  // Preserve access for all organizations that existed before this feature.
  // New tenant registrations use the model default (false) and opt in later.
  await queryInterface.sequelize.query('UPDATE `Tenants` SET `studentsModuleEnabled` = true');
}

export async function down(queryInterface) {
  if (await hasColumn(queryInterface, 'Tenants', 'studentsModuleEnabled')) {
    await queryInterface.removeColumn('Tenants', 'studentsModuleEnabled');
  }
}
