import sequelize from './src/config/db.js';

async function dropIndex() {
  try {
    await sequelize.authenticate();
    console.log('Connected to DB');
    await sequelize.query('ALTER TABLE Students DROP INDEX students_email_tenant_unique;');
    console.log('Index dropped');
  } catch (err) {
    console.error('Error:', err.message);
  } finally {
    process.exit(0);
  }
}

dropIndex();
