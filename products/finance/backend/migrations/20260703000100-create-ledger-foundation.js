export async function up(queryInterface, Sequelize) {
  const existing = () => queryInterface.showAllTables().then((tables) => new Set(tables.map((table) => String(table).toLowerCase())));
  let tables = await existing();
  if (!tables.has('accounts')) await queryInterface.createTable('Accounts', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    name: { type: Sequelize.STRING, allowNull: false, unique: true },
    code: { type: Sequelize.STRING, allowNull: false, unique: true },
    type: { type: Sequelize.ENUM('Asset', 'Liability', 'Equity', 'Income', 'Expense'), allowNull: false },
    isSystem: { type: Sequelize.BOOLEAN, defaultValue: false },
    createdAt: { type: Sequelize.DATE, allowNull: false },
    updatedAt: { type: Sequelize.DATE, allowNull: false },
  });

  tables = await existing();
  if (!tables.has('journalentries')) await queryInterface.createTable('JournalEntries', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    entryDate: { type: Sequelize.DATEONLY, allowNull: false },
    memo: { type: Sequelize.STRING },
    sourceType: { type: Sequelize.STRING, allowNull: false },
    sourceId: { type: Sequelize.INTEGER, allowNull: false },
    createdAt: { type: Sequelize.DATE, allowNull: false },
    updatedAt: { type: Sequelize.DATE, allowNull: false },
  });

  tables = await existing();
  if (!tables.has('journallines')) await queryInterface.createTable('JournalLines', {
    id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
    journalEntryId: {
      type: Sequelize.INTEGER,
      allowNull: false,
      references: { model: 'JournalEntries', key: 'id' },
      onDelete: 'CASCADE',
    },
    accountId: {
      type: Sequelize.INTEGER,
      allowNull: false,
      references: { model: 'Accounts', key: 'id' },
      onDelete: 'RESTRICT',
    },
    debit: { type: Sequelize.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
    credit: { type: Sequelize.DECIMAL(12, 2), allowNull: false, defaultValue: 0 },
    memo: { type: Sequelize.STRING },
    createdAt: { type: Sequelize.DATE, allowNull: false },
    updatedAt: { type: Sequelize.DATE, allowNull: false },
  });
}

export async function down(queryInterface) {
  const tables = new Set((await queryInterface.showAllTables()).map((table) => String(table).toLowerCase()));
  if (tables.has('journallines')) await queryInterface.dropTable('JournalLines');
  if (tables.has('journalentries')) await queryInterface.dropTable('JournalEntries');
  if (tables.has('accounts')) await queryInterface.dropTable('Accounts');
  await queryInterface.sequelize.query('DROP TYPE IF EXISTS "enum_Accounts_type";').catch(() => {});
}
