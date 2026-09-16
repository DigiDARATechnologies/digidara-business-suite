const hasTable = async (queryInterface, name) => (await queryInterface.showAllTables())
  .map(String).some((table) => table.toLowerCase() === name.toLowerCase());

export async function up(queryInterface, Sequelize) {
  const definitions = [
    ['Users', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true }, username: { type: Sequelize.STRING, allowNull: false }, email: { type: Sequelize.STRING, allowNull: false, unique: true }, password: { type: Sequelize.STRING, allowNull: false }, role: { type: Sequelize.STRING, defaultValue: 'User' }, phone: { type: Sequelize.STRING, allowNull: true }, createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    }],
    ['Students', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true }, name: { type: Sequelize.STRING, allowNull: false }, email: { type: Sequelize.STRING, allowNull: false, unique: true }, phone: Sequelize.STRING, course: Sequelize.STRING, fees: Sequelize.DECIMAL(10, 2), status: { type: Sequelize.STRING, defaultValue: 'Active' }, createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    }],
    ['Clients', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true }, clientName: { type: Sequelize.STRING, allowNull: false }, company: Sequelize.STRING, email: { type: Sequelize.STRING, allowNull: false, unique: true }, amount: Sequelize.DECIMAL(10, 2), status: { type: Sequelize.STRING, defaultValue: 'Active' }, createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    }],
    ['Invoices', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true }, invoiceNumber: { type: Sequelize.STRING, allowNull: false, unique: true }, invoiceCategory: { type: Sequelize.ENUM('BB', 'BC', 'BE'), allowNull: false, defaultValue: 'BC' }, amount: { type: Sequelize.DECIMAL(10, 2), allowNull: false }, issueDate: Sequelize.DATEONLY, dueDate: Sequelize.DATEONLY, paymentStatus: { type: Sequelize.STRING, defaultValue: 'Unpaid' }, createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    }],
    ['Expenses', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true }, category: { type: Sequelize.STRING, allowNull: false }, expenseType: { type: Sequelize.ENUM('Direct', 'Indirect'), allowNull: false, defaultValue: 'Indirect' }, amount: { type: Sequelize.DECIMAL(10, 2), allowNull: false }, expenseDate: Sequelize.DATEONLY, description: Sequelize.TEXT, createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    }],
    ['CompanyProfiles', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true }, companyName: { type: Sequelize.STRING, allowNull: false, defaultValue: 'DigiDARA Technologies' }, email: { type: Sequelize.STRING, allowNull: false, defaultValue: 'info@digidaratechnologies.com' }, phone: Sequelize.STRING, gst: Sequelize.STRING, website: Sequelize.STRING, address: Sequelize.TEXT, createdAt: { type: Sequelize.DATE, allowNull: false }, updatedAt: { type: Sequelize.DATE, allowNull: false },
    }],
  ];
  for (const [name, columns] of definitions) if (!await hasTable(queryInterface, name)) await queryInterface.createTable(name, columns);
  for (const [table, column, name] of [['Invoices', 'paymentStatus', 'invoices_payment_status_idx'], ['Invoices', 'issueDate', 'invoices_issue_date_idx'], ['Invoices', 'dueDate', 'invoices_due_date_idx'], ['Expenses', 'expenseDate', 'expenses_expense_date_idx'], ['Expenses', 'category', 'expenses_category_idx']]) {
    const indexes = await queryInterface.showIndex(table);
    if (!indexes.some((index) => index.name === name)) await queryInterface.addIndex(table, [column], { name });
  }
}

export async function down(queryInterface) {
  for (const table of ['CompanyProfiles', 'Expenses', 'Invoices', 'Clients', 'Students', 'Users']) if (await hasTable(queryInterface, table)) await queryInterface.dropTable(table);
}
