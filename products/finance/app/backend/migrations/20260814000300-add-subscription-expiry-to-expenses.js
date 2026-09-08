export async function up(queryInterface, Sequelize) {
  const table = await queryInterface.describeTable('Expenses');

  if (!table.isSubscription) {
    await queryInterface.addColumn('Expenses', 'isSubscription', {
      type: Sequelize.BOOLEAN,
      allowNull: false,
      defaultValue: false,
    });
  }

  if (!table.expiryDate) {
    await queryInterface.addColumn('Expenses', 'expiryDate', {
      type: Sequelize.DATEONLY,
      allowNull: true,
    });
  }

  if (!table.lastExpiryReminderSentAt) {
    await queryInterface.addColumn('Expenses', 'lastExpiryReminderSentAt', {
      type: Sequelize.DATE,
      allowNull: true,
    });
  }
}

export async function down(queryInterface) {
  const table = await queryInterface.describeTable('Expenses');

  if (table.isSubscription) await queryInterface.removeColumn('Expenses', 'isSubscription');
  if (table.expiryDate) await queryInterface.removeColumn('Expenses', 'expiryDate');
  if (table.lastExpiryReminderSentAt) await queryInterface.removeColumn('Expenses', 'lastExpiryReminderSentAt');
}
