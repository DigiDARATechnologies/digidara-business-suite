const tableExists = async (queryInterface, tableName) => (await queryInterface.showAllTables()).map(String).some((name) => name.toLowerCase() === tableName.toLowerCase());

export const up = async (queryInterface, DataTypes) => {
  const invoiceColumns = await queryInterface.describeTable('Invoices');
  const additions = {
    currency: { type: DataTypes.STRING(3), allowNull: false, defaultValue: 'INR' },
    subtotal: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
    taxAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
    discountAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
    totalAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
    notes: { type: DataTypes.TEXT, allowNull: true },
    terms: { type: DataTypes.TEXT, allowNull: true },
    paymentMethod: { type: DataTypes.STRING, allowNull: true },
    gstType: { type: DataTypes.ENUM('IGST', 'CGST_SGST'), allowNull: false, defaultValue: 'IGST' },
    clientName: { type: DataTypes.STRING, allowNull: true },
    clientEmail: { type: DataTypes.STRING, allowNull: true },
    clientPhone: { type: DataTypes.STRING, allowNull: true },
    clientCompany: { type: DataTypes.STRING, allowNull: true },
    clientGST: { type: DataTypes.STRING, allowNull: true },
    clientAddress: { type: DataTypes.TEXT, allowNull: true },
    invoiceStatus: { type: DataTypes.ENUM('Draft', 'Sent', 'Cancelled'), allowNull: false, defaultValue: 'Sent' },
  };
  for (const [column, definition] of Object.entries(additions)) {
    if (!invoiceColumns[column]) await queryInterface.addColumn('Invoices', column, definition);
  }

  await queryInterface.sequelize.query('UPDATE `Invoices` SET `subtotal` = `amount`, `totalAmount` = `amount` WHERE `totalAmount` = 0 AND `amount` <> 0');
  await queryInterface.sequelize.query("UPDATE `Invoices` SET `invoiceStatus` = 'Draft' WHERE LOWER(`paymentStatus`) = 'draft'");
  await queryInterface.sequelize.query("UPDATE `Invoices` SET `invoiceStatus` = 'Cancelled' WHERE LOWER(`paymentStatus`) = 'cancelled'");
  await queryInterface.sequelize.query("UPDATE `Invoices` SET `paymentStatus` = 'Unpaid' WHERE LOWER(`paymentStatus`) IN ('draft', 'cancelled')");

  if (!await tableExists(queryInterface, 'InvoiceItems')) {
    await queryInterface.createTable('InvoiceItems', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
      invoiceId: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Invoices', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
      description: { type: DataTypes.STRING(500), allowNull: false },
      quantity: { type: DataTypes.DECIMAL(12, 3), allowNull: false },
      unitPrice: { type: DataTypes.DECIMAL(12, 2), allowNull: false },
      taxRate: { type: DataTypes.DECIMAL(5, 2), allowNull: false, defaultValue: 0 },
      taxAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
      discountRate: { type: DataTypes.DECIMAL(5, 2), allowNull: false, defaultValue: 0 },
      discountAmount: { type: DataTypes.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
      lineSubtotal: { type: DataTypes.DECIMAL(12, 2), allowNull: false },
      lineTotal: { type: DataTypes.DECIMAL(12, 2), allowNull: false },
      createdAt: { type: DataTypes.DATE, allowNull: false },
      updatedAt: { type: DataTypes.DATE, allowNull: false },
    });
    await queryInterface.addIndex('InvoiceItems', ['invoiceId'], { name: 'invoice_items_invoice_id_idx' });
  }
};

export const down = async (queryInterface) => {
  if (await tableExists(queryInterface, 'InvoiceItems')) await queryInterface.dropTable('InvoiceItems');
  const columns = await queryInterface.describeTable('Invoices');
  for (const column of ['invoiceStatus', 'clientAddress', 'clientGST', 'clientCompany', 'clientPhone', 'clientEmail', 'clientName', 'gstType', 'paymentMethod', 'terms', 'notes', 'totalAmount', 'discountAmount', 'taxAmount', 'subtotal', 'currency']) {
    if (columns[column]) await queryInterface.removeColumn('Invoices', column);
  }
};
