export const up = async (queryInterface, Sequelize) => {
  const tables = ['Clients', 'Students', 'Users'];
  for (const table of tables) {
    try {
      const exists = await queryInterface.tableExists(table);
      if (!exists) continue;

      // Find and remove all single-column unique indexes on 'email'
      const indexes = await queryInterface.showIndex(table);
      const emailIndexes = indexes.filter(i => 
        i.unique && 
        i.fields.length === 1 && 
        i.fields[0].attribute === 'email'
      );
      
      for (const emailIndex of emailIndexes) {
        await queryInterface.removeIndex(table, emailIndex.name);
      }
      
      // Fallback: sometimes the index is just named 'email' or 'email_unique' 
      // if showIndex doesn't parse it well.
      try {
        await queryInterface.removeIndex(table, 'email');
      } catch (e) {
        // ignore if it doesn't exist
      }

      // Add the composite unique index
      await queryInterface.addIndex(table, ['tenantId', 'email'], {
        unique: true,
        name: `${table}_tenantId_email_unique`
      });
    } catch (error) {
      console.error(`Error migrating indexes for table ${table}:`, error.message);
    }
  }
};

export const down = async (queryInterface, Sequelize) => {
  const tables = ['Clients', 'Students', 'Users'];
  for (const table of tables) {
    try {
      const exists = await queryInterface.tableExists(table);
      if (!exists) continue;

      // Remove the composite index
      await queryInterface.removeIndex(table, `${table}_tenantId_email_unique`);
      
      // Restore the single-column unique index
      // Note: This may fail if there are duplicate emails across different tenants!
      await queryInterface.addIndex(table, ['email'], {
        unique: true,
        name: `${table}_email_unique`
      });
    } catch (error) {
      console.error(`Error reverting indexes for table ${table}:`, error.message);
    }
  }
};
