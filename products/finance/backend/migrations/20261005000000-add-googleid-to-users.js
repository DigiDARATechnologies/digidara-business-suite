export async function up(queryInterface, Sequelize) {
  try {
    await queryInterface.addColumn('Users', 'googleId', {
      type: Sequelize.STRING,
      allowNull: true,
      unique: true,
    });
  } catch (error) {
    if (!error.message.includes('Duplicate column name')) {
      throw error;
    }
    console.log("Column 'googleId' already exists, skipping...");
  }
}

export async function down(queryInterface, Sequelize) {
  await queryInterface.removeColumn('Users', 'googleId');
}
