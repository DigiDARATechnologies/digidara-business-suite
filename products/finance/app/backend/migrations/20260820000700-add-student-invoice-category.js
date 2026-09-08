export const up = async (queryInterface, Sequelize) => {
  await queryInterface.changeColumn('Invoices', 'invoiceCategory', {
    type: Sequelize.ENUM('BB', 'BC', 'BE', 'ST'),
    allowNull: false,
    defaultValue: 'BC',
  });
};

export const down = async (queryInterface, Sequelize) => {
  await queryInterface.bulkUpdate('Invoices', { invoiceCategory: 'BC' }, { invoiceCategory: 'ST' });
  await queryInterface.changeColumn('Invoices', 'invoiceCategory', {
    type: Sequelize.ENUM('BB', 'BC', 'BE'),
    allowNull: false,
    defaultValue: 'BC',
  });
};
