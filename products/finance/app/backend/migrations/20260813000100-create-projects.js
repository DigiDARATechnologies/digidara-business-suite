export async function up(queryInterface, Sequelize) {
  const tables = await queryInterface.showAllTables();
  const exists = tables.map(String).some((name) => name.toLowerCase() === 'projects');
  if (!exists) {
    await queryInterface.createTable('Projects', {
      id: { type: Sequelize.INTEGER, autoIncrement: true, primaryKey: true },
      projectName: { type: Sequelize.STRING, allowNull: false },
      clientId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Clients', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
      studentId: { type: Sequelize.INTEGER, allowNull: true, references: { model: 'Students', key: 'id' }, onUpdate: 'CASCADE', onDelete: 'SET NULL' },
      startDate: { type: Sequelize.DATEONLY, allowNull: false },
      endDate: { type: Sequelize.DATEONLY, allowNull: true },
      status: { type: Sequelize.ENUM('Not Started', 'In Progress', 'Completed', 'Delayed'), allowNull: false, defaultValue: 'Not Started' },
      budget: { type: Sequelize.DECIMAL(12, 2), allowNull: true },
      createdAt: { type: Sequelize.DATE, allowNull: false },
      updatedAt: { type: Sequelize.DATE, allowNull: false },
    });
  }
  const indexes = await queryInterface.showIndex('Projects');
  const indexedColumns = new Set(indexes.flatMap((index) => index.fields?.map((field) => field.attribute || field.name) || []));
  const requiredIndexes = [
    ['clientId', 'projects_client_id_idx'],
    ['studentId', 'projects_student_id_idx'],
    ['status', 'projects_status_idx'],
    ['startDate', 'projects_start_date_idx'],
    ['endDate', 'projects_end_date_idx'],
  ];
  for (const [column, name] of requiredIndexes) {
    if (!indexedColumns.has(column)) await queryInterface.addIndex('Projects', [column], { name });
  }
}

export async function down(queryInterface) {
  const tables = await queryInterface.showAllTables();
  if (tables.map(String).some((name) => name.toLowerCase() === 'projects')) {
    await queryInterface.dropTable('Projects');
  }
}
