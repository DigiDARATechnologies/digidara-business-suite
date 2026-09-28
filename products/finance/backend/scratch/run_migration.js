import sequelize from '../src/config/db.js';
async function run() {
    await sequelize.query("DELETE FROM SequelizeMeta WHERE name = '20261001000000-enforce-tenantid-not-null.js'");
    console.log('Deleted');
    process.exit(0);
}
run();
