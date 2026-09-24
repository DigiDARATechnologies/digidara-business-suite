export const up = async (queryInterface, Sequelize) => {
  try {
    await queryInterface.removeConstraint('Invoices', 'invoiceNumber');
  } catch (e) {
    console.log('Constraint Invoices.invoiceNumber not found by constraint name, trying index...');
  }
  try {
    await queryInterface.removeIndex('Invoices', 'invoiceNumber');
  } catch (e) {}
  try {
    await queryInterface.removeIndex('Invoices', 'Invoices_invoiceNumber_unique');
  } catch (e) {}

  try {
    await queryInterface.removeConstraint('Contracts', 'contractNumber');
  } catch (e) {}
  try {
    await queryInterface.removeIndex('Contracts', 'contractNumber');
  } catch (e) {}
  try {
    await queryInterface.removeIndex('Contracts', 'Contracts_contractNumber_unique');
  } catch (e) {}

  await queryInterface.addIndex('Invoices', ['tenantId', 'invoiceNumber'], {
    unique: true,
    name: 'invoices_tenant_invoicenumber_unique',
  });

  await queryInterface.addIndex('Contracts', ['tenantId', 'contractNumber'], {
    unique: true,
    name: 'contracts_tenant_contractnumber_unique',
  });
};

export const down = async (queryInterface, Sequelize) => {
  await queryInterface.removeIndex('Invoices', 'invoices_tenant_invoicenumber_unique');
  await queryInterface.removeIndex('Contracts', 'contracts_tenant_contractnumber_unique');
  
  try {
    await queryInterface.addIndex('Invoices', ['invoiceNumber'], {
      unique: true,
      name: 'invoiceNumber'
    });
  } catch(e) {}
  try {
    await queryInterface.addIndex('Contracts', ['contractNumber'], {
      unique: true,
      name: 'contractNumber'
    });
  } catch(e) {}
};
