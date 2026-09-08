const tableExists = async (queryInterface, tableName) => (await queryInterface.showAllTables()).map(String).some((name) => name.toLowerCase() === tableName.toLowerCase());

export const up = async (queryInterface, DataTypes) => {
  if (await tableExists(queryInterface, 'InvoiceDeliveryHistories')) return;
  await queryInterface.createTable('InvoiceDeliveryHistories', {
    id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
    invoiceId: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Invoices', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
    deliveryType: { type: DataTypes.ENUM('Paid Invoice'), allowNull: false, defaultValue: 'Paid Invoice' },
    recipientType: { type: DataTypes.ENUM('Client', 'Student'), allowNull: false },
    recipientEmail: { type: DataTypes.STRING, allowNull: false },
    status: { type: DataTypes.ENUM('Pending', 'Sent', 'Failed'), allowNull: false, defaultValue: 'Pending' },
    sentAt: { type: DataTypes.DATE, allowNull: true }, messageId: { type: DataTypes.STRING, allowNull: true }, errorMessage: { type: DataTypes.STRING(500), allowNull: true },
    createdAt: { type: DataTypes.DATE, allowNull: false }, updatedAt: { type: DataTypes.DATE, allowNull: false },
  });
  await queryInterface.addIndex('InvoiceDeliveryHistories', ['invoiceId', 'deliveryType'], { unique: true, name: 'uq_invoice_delivery_type' });
};

export const down = async (queryInterface) => {
  if (await tableExists(queryInterface, 'InvoiceDeliveryHistories')) await queryInterface.dropTable('InvoiceDeliveryHistories');
};
