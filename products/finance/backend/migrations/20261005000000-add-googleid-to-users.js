export async function up(queryInterface, Sequelize) {
  await queryInterface.addColumn('Users', 'googleId', {
    type: Sequelize.STRING,
    allowNull: true,
    unique: true,
  });
}

export async function down(queryInterface, Sequelize) {
  await queryInterface.removeColumn('Users', 'googleId');
}
