export async function up(queryInterface, Sequelize) {
  const tables = await queryInterface.showAllTables();
  const exists = tables.map(String).some((name) => name.toLowerCase() === 'paymentmatches');
  if (!exists) {
    await queryInterface.createTable('PaymentMatches', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
      paymentId: {
        type: Sequelize.INTEGER,
        allowNull: false,
        references: { model: 'Payments', key: 'id' },
        onUpdate: 'CASCADE',
        onDelete: 'CASCADE',
      },
      matchedInvoiceId: {
        type: Sequelize.INTEGER,
        allowNull: true,
        references: { model: 'Invoices', key: 'id' },
        onUpdate: 'CASCADE',
        onDelete: 'SET NULL',
      },
      candidateInvoiceIds: { type: Sequelize.JSON, allowNull: true, comment: 'Ordered array of candidate invoice IDs with scores' },
      confidence: { type: Sequelize.ENUM('high', 'medium', 'low'), allowNull: false },
      status: {
        type: Sequelize.ENUM('auto_matched', 'needs_review', 'confirmed', 'dismissed'),
        allowNull: false,
        defaultValue: 'needs_review',
      },
      matchedBy: { type: Sequelize.ENUM('agent', 'human'), allowNull: true },
      reviewedBy: {
        type: Sequelize.INTEGER,
        allowNull: true,
        references: { model: 'Users', key: 'id' },
        onUpdate: 'CASCADE',
        onDelete: 'SET NULL',
      },
      agentScore: { type: Sequelize.DECIMAL(5, 2), allowNull: true, comment: 'Raw matching score 0-100' },
      notes: { type: Sequelize.TEXT, allowNull: true },
      createdAt: { type: Sequelize.DATE, allowNull: false },
      updatedAt: { type: Sequelize.DATE, allowNull: false },
    });
  }

  const indexes = await queryInterface.showIndex('PaymentMatches');
  const indexedColumns = new Set(indexes.flatMap((idx) => idx.fields?.map((f) => f.attribute || f.name) || []));

  const requiredIndexes = [
    ['paymentId', 'pm_payment_id_idx'],
    ['status', 'pm_status_idx'],
    ['confidence', 'pm_confidence_idx'],
    ['matchedInvoiceId', 'pm_matched_invoice_id_idx'],
  ];
  for (const [column, name] of requiredIndexes) {
    if (!indexedColumns.has(column)) await queryInterface.addIndex('PaymentMatches', [column], { name });
  }
}

export async function down(queryInterface) {
  const tables = await queryInterface.showAllTables();
  if (tables.map(String).some((name) => name.toLowerCase() === 'paymentmatches')) {
    await queryInterface.dropTable('PaymentMatches');
  }
}
