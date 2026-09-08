const hasColumn = async (queryInterface, table, column) => Object.hasOwn(await queryInterface.describeTable(table), column);

export const up = async (queryInterface, DataTypes) => {
  if (!await hasColumn(queryInterface, 'Subscriptions', 'subscribedMobile')) {
    await queryInterface.addColumn('Subscriptions', 'subscribedMobile', { type: DataTypes.STRING(32), allowNull: true });
  }
};

export const down = async (queryInterface) => {
  if (await hasColumn(queryInterface, 'Subscriptions', 'subscribedMobile')) {
    await queryInterface.removeColumn('Subscriptions', 'subscribedMobile');
  }
};
