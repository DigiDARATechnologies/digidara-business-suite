const tableExists = async (queryInterface, tableName) => (await queryInterface.showAllTables()).map(String).some((name) => name.toLowerCase() === tableName.toLowerCase());
const addColumnIfMissing = async (queryInterface, table, column, definition) => {
  const columns = await queryInterface.describeTable(table);
  if (!columns[column]) await queryInterface.addColumn(table, column, definition);
};

export const up = async (queryInterface, DataTypes) => {
  await addColumnIfMissing(queryInterface, 'ContractDocuments', 'versionNumber', { type: DataTypes.INTEGER, allowNull: true });
  await addColumnIfMissing(queryInterface, 'ContractDocuments', 'contractVersionNumber', { type: DataTypes.INTEGER, allowNull: true });
  await queryInterface.changeColumn('Contracts', 'status', { type: DataTypes.ENUM('Draft', 'Under Review', 'Ready to Send', 'Sent to Client', 'Pending Signature', 'Active', 'Cancelled', 'Terminated', 'Approved', 'Sent', 'Accepted', 'Completed'), allowNull: false, defaultValue: 'Draft' });
  if (!await tableExists(queryInterface, 'ContractSendHistories')) {
    await queryInterface.createTable('ContractSendHistories', {
      id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
      contractId: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'Contracts', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
      contractDocumentId: { type: DataTypes.INTEGER, allowNull: false, references: { model: 'ContractDocuments', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
      recipientEmail: { type: DataTypes.STRING, allowNull: false }, sentBy: { type: DataTypes.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
      sentAt: { type: DataTypes.DATE, allowNull: true }, status: { type: DataTypes.ENUM('Pending', 'Sent', 'Failed'), allowNull: false, defaultValue: 'Pending' }, messageId: { type: DataTypes.STRING, allowNull: true }, errorMessage: { type: DataTypes.STRING(500), allowNull: true }, createdAt: { type: DataTypes.DATE, allowNull: false },
    });
    await queryInterface.addIndex('ContractSendHistories', ['contractId', 'createdAt'], { name: 'contract_send_history_contract_created_idx' });
  }
};

export const down = async (queryInterface) => {
  if (await tableExists(queryInterface, 'ContractSendHistories')) await queryInterface.dropTable('ContractSendHistories');
  const columns = await queryInterface.describeTable('ContractDocuments');
  if (columns.contractVersionNumber) await queryInterface.removeColumn('ContractDocuments', 'contractVersionNumber');
  if (columns.versionNumber) await queryInterface.removeColumn('ContractDocuments', 'versionNumber');
};
