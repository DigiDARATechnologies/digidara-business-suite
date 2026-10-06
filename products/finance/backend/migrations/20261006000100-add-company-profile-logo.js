const hasColumn = async (queryInterface, table, column) => {
  const definition = await queryInterface.describeTable(table);
  return Boolean(definition[column]);
};

export async function up(queryInterface, Sequelize) {
  if (!await hasColumn(queryInterface, 'CompanyProfiles', 'logoDataUrl')) {
    await queryInterface.addColumn('CompanyProfiles', 'logoDataUrl', {
      type: Sequelize.TEXT('medium'),
      allowNull: true,
    });
  }
}

export async function down(queryInterface) {
  if (await hasColumn(queryInterface, 'CompanyProfiles', 'logoDataUrl')) {
    await queryInterface.removeColumn('CompanyProfiles', 'logoDataUrl');
  }
}
