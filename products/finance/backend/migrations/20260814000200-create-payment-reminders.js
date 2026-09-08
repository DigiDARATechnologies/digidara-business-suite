export async function up(queryInterface, Sequelize) {
  const tables = await queryInterface.showAllTables();
  const exists = tables.map(String).some((name) => name.toLowerCase() === 'paymentreminders');
  if (!exists) {
    await queryInterface.createTable('PaymentReminders', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
      invoiceId: {
        type: Sequelize.INTEGER,
        allowNull: false,
        references: { model: 'Invoices', key: 'id' },
        onUpdate: 'CASCADE',
        onDelete: 'CASCADE',
      },
      recipientEmail: { type: Sequelize.STRING, allowNull: false },
      recipientName: { type: Sequelize.STRING, allowNull: true },
      tier: {
        type: Sequelize.ENUM('upcoming', 'polite', 'firm', 'final_notice'),
        allowNull: false,
      },
      daysOverdue: { type: Sequelize.INTEGER, allowNull: false },
      sentAt: { type: Sequelize.DATE, allowNull: false },
      status: {
        type: Sequelize.ENUM('sent', 'failed'),
        allowNull: false,
        defaultValue: 'sent',
      },
      errorMessage: { type: Sequelize.TEXT, allowNull: true },
      sentBy: {
        type: Sequelize.ENUM('agent', 'human'),
        allowNull: false,
        defaultValue: 'agent',
      },
      createdAt: { type: Sequelize.DATE, allowNull: false },
      updatedAt: { type: Sequelize.DATE, allowNull: false },
    });
  }

  const indexes = await queryInterface.showIndex('PaymentReminders');
  const indexedColumns = new Set(indexes.flatMap((idx) => idx.fields?.map((f) => f.attribute || f.name) || []));

  const requiredIndexes = [
    ['invoiceId', 'pr_invoice_id_idx'],
    ['sentAt', 'pr_sent_at_idx'],
    ['status', 'pr_status_idx'],
    ['tier', 'pr_tier_idx'],
  ];
  for (const [column, name] of requiredIndexes) {
    if (!indexedColumns.has(column)) await queryInterface.addIndex('PaymentReminders', [column], { name });
  }
}

export async function down(queryInterface) {
  const tables = await queryInterface.showAllTables();
  if (tables.map(String).some((name) => name.toLowerCase() === 'paymentreminders')) {
    await queryInterface.dropTable('PaymentReminders');
  }
}
