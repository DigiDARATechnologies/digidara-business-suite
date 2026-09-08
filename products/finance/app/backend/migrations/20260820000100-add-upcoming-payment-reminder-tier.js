export const up = async (queryInterface, DataTypes) => {
  const columns = await queryInterface.describeTable('PaymentReminders');
  if (!columns.tier) throw new Error('PaymentReminders.tier does not exist. Apply the payment-reminders migration first.');
  await queryInterface.changeColumn('PaymentReminders', 'tier', {
    type: DataTypes.ENUM('upcoming', 'polite', 'firm', 'final_notice'),
    allowNull: false,
  });
};

export const down = async (queryInterface, DataTypes) => {
  await queryInterface.sequelize.query("UPDATE `PaymentReminders` SET `tier` = 'polite' WHERE `tier` = 'upcoming'");
  await queryInterface.changeColumn('PaymentReminders', 'tier', {
    type: DataTypes.ENUM('polite', 'firm', 'final_notice'),
    allowNull: false,
  });
};
