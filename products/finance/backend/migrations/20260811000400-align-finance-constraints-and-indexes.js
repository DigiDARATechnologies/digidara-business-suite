const replacePaymentTargetConstraint = async (queryInterface, columnName, targetTable, onDelete) => {
  const references = await queryInterface.getForeignKeyReferencesForTable('Payments');
  for (const reference of references.filter((item) => item.columnName === columnName)) await queryInterface.removeConstraint('Payments', reference.constraintName);
  await queryInterface.addConstraint('Payments', {
    fields: [columnName],
    type: 'foreign key',
    name: `payments_${columnName.toLowerCase()}_fk`,
    references: { table: targetTable, field: 'id' },
    onUpdate: 'CASCADE',
    onDelete,
  });
};

export async function up(queryInterface) {
  await replacePaymentTargetConstraint(queryInterface, 'invoiceId', 'Invoices', 'RESTRICT');
  await replacePaymentTargetConstraint(queryInterface, 'studentId', 'Students', 'RESTRICT');

  const indexes = await queryInterface.showIndex('Invoices');
  const invoiceNumberIndexes = indexes.filter((index) => index.unique && index.fields?.some((field) => (field.attribute || field.name) === 'invoiceNumber'));
  const keep = invoiceNumberIndexes.find((index) => index.name === 'invoiceNumber') || invoiceNumberIndexes[0];
  for (const index of invoiceNumberIndexes) if (index.name !== keep?.name) await queryInterface.removeIndex('Invoices', index.name);
}

export async function down(queryInterface) {
  await replacePaymentTargetConstraint(queryInterface, 'invoiceId', 'Invoices', 'SET NULL');
  await replacePaymentTargetConstraint(queryInterface, 'studentId', 'Students', 'SET NULL');
  // Redundant legacy indexes are intentionally not recreated; one unique invoiceNumber index remains throughout.
}
