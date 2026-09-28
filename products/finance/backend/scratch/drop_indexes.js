import sequelize from '../src/config/db.js';
async function run() {
    const tables = ['Clients', 'Students', 'Users'];
    for (const table of tables) {
        const [res] = await sequelize.query(`SHOW INDEXES FROM ${table}`);
        const emailIndexes = res.filter(r => r.Column_name === 'email' && r.Non_unique === 0 && r.Key_name !== `${table}_tenantId_email_unique` && r.Key_name !== `${table}_tenant_email_unique`);
        
        // group by Key_name
        const keys = [...new Set(emailIndexes.map(r => r.Key_name))];
        for (const key of keys) {
            console.log(`Dropping ${key} from ${table}...`);
            await sequelize.query(`ALTER TABLE ${table} DROP INDEX ${key}`);
        }
    }
    console.log('Done');
    process.exit(0);
}
run();
