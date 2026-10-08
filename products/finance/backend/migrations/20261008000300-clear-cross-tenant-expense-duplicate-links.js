export const up = async (queryInterface) => {
  await queryInterface.sequelize.query(`
    UPDATE ExpenseDocuments AS source
    LEFT JOIN Users AS sourceUser ON sourceUser.id = source.uploadedBy
    LEFT JOIN ExpenseDocuments AS duplicateDocument ON duplicateDocument.id = source.duplicateOfDocumentId
    LEFT JOIN Users AS duplicateUser ON duplicateUser.id = duplicateDocument.uploadedBy
    SET source.duplicateOfDocumentId = NULL
    WHERE source.duplicateOfDocumentId IS NOT NULL
      AND (duplicateDocument.id IS NULL OR sourceUser.tenantId IS NULL OR duplicateUser.tenantId IS NULL OR sourceUser.tenantId <> duplicateUser.tenantId)
  `);
};

export const down = async () => {
  // Historical cross-tenant links are intentionally not restored.
};
