export async function up(queryInterface, Sequelize) {
  const tables = await queryInterface.showAllTables();
  const exists = tables.map(String).some((name) => name.toLowerCase() === 'payments');
  if (!exists) await queryInterface.createTable('Payments', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    invoiceId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Invoices', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
    studentId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Students', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
    clientId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Clients', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
    paymentType: { type: Sequelize.ENUM('invoice', 'student_fee'), allowNull: false },
    amount: { type: Sequelize.DECIMAL(12, 2), allowNull: false },
    paymentDate: { type: Sequelize.DATE, allowNull: false },
    paymentMethod: { type: Sequelize.ENUM('Cash', 'UPI', 'Bank Transfer', 'Card', 'Cheque', 'Other'), allowNull: false },
    referenceNumber: { type: Sequelize.STRING, allowNull: true },
    notes: { type: Sequelize.TEXT, allowNull: true },
    status: { type: Sequelize.ENUM('completed', 'reversed'), allowNull: false, defaultValue: 'completed' },
    recordedBy: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
    createdAt: { type: Sequelize.DATE, allowNull: false },
    updatedAt: { type: Sequelize.DATE, allowNull: false },
  });
  const indexes = await queryInterface.showIndex('Payments');
  const indexedColumns = new Set(indexes.flatMap((index) => index.fields?.map((field) => field.attribute || field.name) || []));
  const requiredIndexes = [
    ['invoiceId', 'payments_invoice_id_idx'],
    ['studentId', 'payments_student_id_idx'],
    ['clientId', 'payments_client_id_idx'],
    ['paymentDate', 'payments_payment_date_idx'],
    ['status', 'payments_status_idx'],
  ];
  for (const [column, name] of requiredIndexes) {
    if (!indexedColumns.has(column)) await queryInterface.addIndex('Payments', [column], { name });
  }
}

export async function down(queryInterface) {
  const tables = await queryInterface.showAllTables();
  if (tables.map(String).some((name) => name.toLowerCase() === 'payments')) await queryInterface.dropTable('Payments');
}
