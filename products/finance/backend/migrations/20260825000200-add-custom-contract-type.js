const PREDEFINED_SQL = "'Service Agreement','Software Development Contract','Maintenance / AMC Contract','Consulting Agreement','Statement of Work (SOW)','Retainer Agreement','NDA','Other'";

export const up = async (queryInterface, Sequelize) => {
  const columns = await queryInterface.describeTable('Contracts');
  // Some early deployments created Contracts before contractType was added.
  // Bring those databases to the expected baseline before transforming values.
  if (!Object.hasOwn(columns, 'contractType')) {
    await queryInterface.addColumn('Contracts', 'contractType', { type: Sequelize.STRING, allowNull: true });
  }
  if (!Object.hasOwn(columns, 'customContractType')) await queryInterface.addColumn('Contracts', 'customContractType', { type: Sequelize.STRING, allowNull: true });
  await queryInterface.sequelize.query(`UPDATE Contracts SET customContractType = contractType, contractType = 'Other' WHERE contractType IS NOT NULL AND contractType NOT IN (${PREDEFINED_SQL})`);
};

export const down = async (queryInterface) => {
  const columns = await queryInterface.describeTable('Contracts');
  if (!Object.hasOwn(columns, 'customContractType')) return;
  await queryInterface.sequelize.query("UPDATE Contracts SET contractType = customContractType WHERE contractType = 'Other' AND customContractType IS NOT NULL");
  await queryInterface.removeColumn('Contracts', 'customContractType');
};
