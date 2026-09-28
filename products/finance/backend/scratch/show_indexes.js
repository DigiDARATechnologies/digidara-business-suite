import sequelize from '../src/config/db.js';
async function run() {
    const [res] = await sequelize.query("SHOW INDEXES FROM Clients");
    console.log(res);
    process.exit(0);
}
run();
