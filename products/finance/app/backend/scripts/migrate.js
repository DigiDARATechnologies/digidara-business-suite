import sequelize, { connectDB } from '../src/config/db.js';
import { migrateDown, migrateUp, migrationStatus } from '../src/config/migrations.js';

const command = process.argv[2] || 'status';
try {
  await connectDB();
  const status = command === 'up' ? await migrateUp(sequelize) : command === 'down' ? await migrateDown(sequelize) : await migrationStatus(sequelize);
  for (const migration of status) console.log(`${migration.status.padEnd(7)} ${migration.name}`);
} catch (error) {
  console.error(`Migration ${command} failed:`, error.message);
  process.exitCode = 1;
} finally {
  await sequelize.close();
}
