export const up = async (queryInterface, DataTypes) => {
  const columns = await queryInterface.describeTable('InvoiceItems');
  if (!columns.sortOrder) {
    await queryInterface.addColumn('InvoiceItems', 'sortOrder', { type: DataTypes.INTEGER, allowNull: false, defaultValue: 0 });
  }
};

export const down = async (queryInterface) => {
  const columns = await queryInterface.describeTable('InvoiceItems');
  if (columns.sortOrder) await queryInterface.removeColumn('InvoiceItems', 'sortOrder');
};
