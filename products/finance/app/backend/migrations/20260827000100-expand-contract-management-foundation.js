import { literal } from 'sequelize';

const tableExists = async (queryInterface, tableName) => {
  const tables = (await queryInterface.showAllTables()).map(String).map((name) => name.toLowerCase());
  return tables.includes(tableName.toLowerCase());
};

const addColumnIfMissing = async (queryInterface, _Sequelize, tableName, columnName, definition) => {
  const columns = await queryInterface.describeTable(tableName);
  if (!Object.hasOwn(columns, columnName)) await queryInterface.addColumn(tableName, columnName, definition);
};

const addIndexSafe = async (queryInterface, tableName, fields, name, options = {}) => {
  try { await queryInterface.addIndex(tableName, fields, { name, ...options }); } catch (error) { if (!String(error?.message || '').includes('Duplicate')) throw error; }
};

export const up = async (queryInterface, Sequelize) => {
  if (!(await tableExists(queryInterface, 'Contracts'))) return;

  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'projectId', { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Projects', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' });
  await queryInterface.changeColumn('Contracts', 'projectId', { type: Sequelize.INTEGER, allowNull: true });
  await queryInterface.changeColumn('Contracts', 'status', { type: Sequelize.ENUM('Draft', 'Under Review', 'Approved', 'Sent', 'Accepted', 'Active', 'Completed', 'Cancelled', 'Terminated', 'Pending Signature'), allowNull: false, defaultValue: 'Draft' });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'clientId', { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Clients', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'RESTRICT' });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'contractDate', { type: Sequelize.DATEONLY, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'effectiveDate', { type: Sequelize.DATEONLY, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'contractValue', { type: Sequelize.DECIMAL(12, 2), allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'paymentTerms', { type: Sequelize.TEXT, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'signedDate', { type: Sequelize.DATEONLY, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'workType', { type: Sequelize.STRING, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'baseValue', { type: Sequelize.DECIMAL(12, 2), allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'taxAmount', { type: Sequelize.DECIMAL(12, 2), allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'totalValue', { type: Sequelize.DECIMAL(12, 2), allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'approvedBy', { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'approvedAt', { type: Sequelize.DATE, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'acceptedByName', { type: Sequelize.STRING, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'acceptanceMethod', { type: Sequelize.STRING, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'acceptedAt', { type: Sequelize.DATE, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'completedAt', { type: Sequelize.DATE, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'Contracts', 'currentVersion', { type: Sequelize.INTEGER, allowNull: false, defaultValue: 1 });
  await queryInterface.sequelize.query('UPDATE Contracts c LEFT JOIN Projects p ON c.projectId = p.id SET c.clientId = p.clientId WHERE c.clientId IS NULL AND p.clientId IS NOT NULL');
  await queryInterface.sequelize.query('UPDATE Contracts SET contractDate = COALESCE(contractDate, effectiveDate, startDate, DATE(createdAt), CURRENT_DATE)');
  await queryInterface.sequelize.query('UPDATE Contracts SET baseValue = COALESCE(baseValue, contractValue), totalValue = COALESCE(totalValue, contractValue), taxAmount = COALESCE(taxAmount, 0)');
  await addIndexSafe(queryInterface, 'Contracts', ['clientId'], 'idx_contracts_client_id');
  await addIndexSafe(queryInterface, 'Contracts', ['status'], 'idx_contracts_status');

  if (!(await tableExists(queryInterface, 'ContractTemplates'))) await queryInterface.createTable('ContractTemplates', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    name: { type: Sequelize.STRING, allowNull: false },
    contractType: { type: Sequelize.STRING, allowNull: false },
    defaultCurrency: { type: Sequelize.STRING(3), allowNull: false, defaultValue: 'INR' },
    description: { type: Sequelize.TEXT, allowNull: true },
    terms: { type: Sequelize.TEXT, allowNull: true },
    isActive: { type: Sequelize.BOOLEAN, allowNull: false, defaultValue: true },
    createdAt: { type: Sequelize.DATE, allowNull: false, defaultValue: literal('CURRENT_TIMESTAMP') },
    updatedAt: { type: Sequelize.DATE, allowNull: false, defaultValue: literal('CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP') },
  });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractTemplates', 'contractType', { type: Sequelize.STRING, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractTemplates', 'defaultCurrency', { type: Sequelize.STRING(3), allowNull: false, defaultValue: 'INR' });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractTemplates', 'terms', { type: Sequelize.TEXT, allowNull: true });

  if (!(await tableExists(queryInterface, 'ContractSections'))) await queryInterface.createTable('ContractSections', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    templateId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'ContractTemplates', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
    contractId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Contracts', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
    title: { type: Sequelize.STRING, allowNull: false },
    body: { type: Sequelize.TEXT, allowNull: false },
    isLegalProtection: { type: Sequelize.BOOLEAN, allowNull: false, defaultValue: false },
    sortOrder: { type: Sequelize.INTEGER, allowNull: false, defaultValue: 0 },
    createdAt: { type: Sequelize.DATE, allowNull: false, defaultValue: literal('CURRENT_TIMESTAMP') },
    updatedAt: { type: Sequelize.DATE, allowNull: false, defaultValue: literal('CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP') },
  });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractSections', 'templateId', { type: Sequelize.INTEGER, allowNull: true, references: { model: 'ContractTemplates', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractSections', 'body', { type: Sequelize.TEXT, allowNull: true });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractSections', 'isLegalProtection', { type: Sequelize.BOOLEAN, allowNull: false, defaultValue: false });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractSections', 'sortOrder', { type: Sequelize.INTEGER, allowNull: false, defaultValue: 0 });

  if (!(await tableExists(queryInterface, 'ContractMilestones'))) await queryInterface.createTable('ContractMilestones', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    contractId: { type: Sequelize.INTEGER, allowNull: false, references: { model: 'Contracts', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
    title: { type: Sequelize.STRING, allowNull: false },
    description: { type: Sequelize.TEXT, allowNull: true },
    dueDate: { type: Sequelize.DATEONLY, allowNull: true },
    amount: { type: Sequelize.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
    status: { type: Sequelize.ENUM('Pending', 'Ready To Invoice', 'Invoiced', 'Paid', 'Waived'), allowNull: false, defaultValue: 'Pending' },
    sortOrder: { type: Sequelize.INTEGER, allowNull: false, defaultValue: 0 },
    createdAt: { type: Sequelize.DATE, allowNull: false, defaultValue: literal('CURRENT_TIMESTAMP') },
    updatedAt: { type: Sequelize.DATE, allowNull: false, defaultValue: literal('CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP') },
  });
  await addColumnIfMissing(queryInterface, Sequelize, 'ContractMilestones', 'sortOrder', { type: Sequelize.INTEGER, allowNull: false, defaultValue: 0 });

  if (!(await tableExists(queryInterface, 'ContractVersions'))) await queryInterface.createTable('ContractVersions', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    contractId: { type: Sequelize.INTEGER, allowNull: false, references: { model: 'Contracts', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'CASCADE' },
    versionNumber: { type: Sequelize.INTEGER, allowNull: false },
    changeSummary: { type: Sequelize.TEXT, allowNull: true },
    snapshot: { type: Sequelize.JSON, allowNull: true },
    createdBy: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Users', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
    createdAt: { type: Sequelize.DATE, allowNull: false, defaultValue: literal('CURRENT_TIMESTAMP') },
  });
  await addIndexSafe(queryInterface, 'ContractVersions', ['contractId', 'versionNumber'], 'uq_contract_versions_contract_version', { unique: true });

  await addColumnIfMissing(queryInterface, Sequelize, 'Invoices', 'contractId', { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Contracts', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' });
  await addColumnIfMissing(queryInterface, Sequelize, 'Invoices', 'milestoneId', { type: Sequelize.INTEGER, allowNull: true, references: { model: 'ContractMilestones', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' });
  await addIndexSafe(queryInterface, 'Invoices', ['contractId'], 'idx_invoices_contract_id');
  await addIndexSafe(queryInterface, 'Invoices', ['milestoneId'], 'idx_invoices_milestone_id');
};

export const down = async () => {};
