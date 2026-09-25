export const up = async (queryInterface, Sequelize) => {
  await queryInterface.changeColumn('Invoices', 'amount', {
    type: Sequelize.DECIMAL(12, 2),
    allowNull: false,
  });
};

export const down = async (queryInterface, Sequelize) => {
  await queryInterface.changeColumn('Invoices', 'amount', {
    type: Sequelize.DECIMAL(10, 2),
    allowNull: false,
  });
};
