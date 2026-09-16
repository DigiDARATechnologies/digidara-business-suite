const hasTable = async (qi, name) => (await qi.showAllTables()).map(String).some(t => t.toLowerCase() === name.toLowerCase());

export const up = async (qi, DataTypes) => {
  // Use raw SQL with backticks for MySQL compatibility
  const tableExists = await hasTable(qi, 'SaaSPlans');
  if (!tableExists) {
    // Create table with proper MySQL syntax
    await qi.sequelize.query(`
      CREATE TABLE \`SaaSPlans\` (
        id INT AUTO_INCREMENT PRIMARY KEY,
        name VARCHAR(255) NOT NULL,
        slug VARCHAR(255) NOT NULL UNIQUE,
        description TEXT NULL,
        price DECIMAL(10,2) NOT NULL DEFAULT 0,
        currency VARCHAR(10) NOT NULL DEFAULT 'USD',
        billingInterval ENUM('monthly','yearly') NOT NULL DEFAULT 'monthly',
        active BOOLEAN NOT NULL DEFAULT true,
        createdAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updatedAt DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
      ) ENGINE=InnoDB;
    `);
    // Insert default Free plan, ignore if already exists
    await qi.sequelize.query(`
      INSERT IGNORE INTO \`SaaSPlans\` (name, slug, description, price, currency, billingInterval, active, createdAt, updatedAt)
      VALUES ('Free', 'free', 'Default free plan', 0, 'USD', 'monthly', true, NOW(), NOW());
    `);
  }
};

export const down = async (qi) => {
  const tableExists = await hasTable(qi, 'SaaSPlans');
  if (tableExists) {
    await qi.sequelize.query('DROP TABLE IF EXISTS `SaaSPlans`;');
  }
};
