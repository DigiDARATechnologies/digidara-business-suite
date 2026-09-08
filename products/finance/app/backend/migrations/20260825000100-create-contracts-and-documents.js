const tableExists = async (queryInterface, name) => (await queryInterface.showAllTables()).map(String).some((table) => table.toLowerCase() === name.toLowerCase());

export const up = async (queryInterface, Sequelize) => {
  if (!await tableExists(queryInterface, 'Contracts')) {
    await queryInterface.createTable('Contracts', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
      projectId: { type: Sequelize.INTEGER, allowNull: false, references: { model: 'Projects', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
      contractNumber: { type: Sequelize.STRING, allowNull: true, unique: true },
      title: { type: Sequelize.STRING, allowNull: true },
      description: { type: Sequelize.TEXT, allowNull: true },
      contractType: { type: Sequelize.STRING, allowNull: true },
      status: { type: Sequelize.ENUM('Draft', 'Pending Signature', 'Active', 'Cancelled', 'Terminated'), allowNull: false, defaultValue: 'Draft' },
      contractDate: { type: Sequelize.DATEONLY, allowNull: true }, effectiveDate: { type: Sequelize.DATEONLY, allowNull: true }, startDate: { type: Sequelize.DATEONLY, allowNull: true }, endDate: { type: Sequelize.DATEONLY, allowNull: true },
      contractValue: { type: Sequelize.DECIMAL(12, 2), allowNull: true }, currency: { type: Sequelize.ENUM('INR', 'USD'), allowNull: false, defaultValue: 'INR' },
      paymentTerms: { type: Sequelize.TEXT, allowNull: true }, signedDate: { type: Sequelize.DATEONLY, allowNull: true }, notes: { type: Sequelize.TEXT, allowNull: true },
      createdBy: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
      createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    });
    await queryInterface.addIndex('Contracts', ['projectId'], { name: 'contracts_project_id_idx' });
    await queryInterface.addIndex('Contracts', ['status'], { name: 'contracts_status_idx' });
    await queryInterface.addIndex('Contracts', ['endDate'], { name: 'contracts_end_date_idx' });
  }
  if (!await tableExists(queryInterface, 'ContractDocuments')) {
    await queryInterface.createTable('ContractDocuments', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
      contractId: { type: Sequelize.INTEGER, allowNull: false, references: { model: 'Contracts', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' },
      uploadedBy: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
      documentType: { type: Sequelize.STRING, allowNull: false }, originalFilename: { type: Sequelize.STRING, allowNull: false }, storedFilename: { type: Sequelize.STRING, allowNull: false, unique: true },
      mimeType: { type: Sequelize.STRING, allowNull: false }, fileSize: { type: Sequelize.BIGINT, allowNull: false }, sha256Hash: { type: Sequelize.STRING(64), allowNull: false }, storagePath: { type: Sequelize.STRING, allowNull: false }, description: { type: Sequelize.TEXT, allowNull: true },
      createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    });
    await queryInterface.addIndex('ContractDocuments', ['contractId'], { name: 'contract_documents_contract_id_idx' });
    await queryInterface.addIndex('ContractDocuments', ['sha256Hash'], { name: 'contract_documents_sha256_idx' });
  }
};

export const down = async (queryInterface) => {
  if (await tableExists(queryInterface, 'ContractDocuments')) await queryInterface.dropTable('ContractDocuments');
  if (await tableExists(queryInterface, 'Contracts')) await queryInterface.dropTable('Contracts');
};
