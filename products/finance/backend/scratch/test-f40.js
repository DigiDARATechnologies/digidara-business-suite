import sequelize from '../src/config/db.js';

async function testBug() {
    let success = true;
    try {
        // Find existing tenants
        const [[tenant1]] = await sequelize.query(`SELECT id FROM Tenants LIMIT 1`);
        const [[tenant2]] = await sequelize.query(`SELECT id FROM Tenants LIMIT 1 OFFSET 1`);
        
        if (!tenant1 || !tenant2) {
            console.error('Need at least two tenants to test this!');
            success = false;
            return;
        }

        // Clean up from previous runs if any
        await sequelize.query(`DELETE FROM Clients WHERE email = 'test.unique@example.com'`);

        console.log(`Inserting client into tenant ${tenant1.id}`);
        await sequelize.query(`INSERT INTO Clients (clientName, email, tenantId, createdAt, updatedAt) VALUES ('Test1', 'test.unique@example.com', ${tenant1.id}, NOW(), NOW())`);
        
        console.log(`Inserting client with same email into tenant ${tenant2.id}`);
        try {
            await sequelize.query(`INSERT INTO Clients (clientName, email, tenantId, createdAt, updatedAt) VALUES ('Test2', 'test.unique@example.com', ${tenant2.id}, NOW(), NOW())`);
            console.log('PASS: Inserted second client with same email in different tenant.');
        } catch (e) {
            console.error('FAIL: Could not insert into second tenant! Error:', e.message);
            success = false;
        }
        
        console.log(`Inserting client with same email into tenant ${tenant1.id} (Should fail)`);
        try {
            await sequelize.query(`INSERT INTO Clients (clientName, email, tenantId, createdAt, updatedAt) VALUES ('Test3', 'test.unique@example.com', ${tenant1.id}, NOW(), NOW())`);
            console.error('FAIL: Was able to insert duplicate email into same tenant!');
            success = false;
        } catch (e) {
            console.log('PASS: Caught expected error for duplicate in same tenant:', e.message);
        }

        // Clean up
        await sequelize.query(`DELETE FROM Clients WHERE email = 'test.unique@example.com'`);

    } catch (err) {
        console.error('Error during test:', err);
        success = false;
    } finally {
        if (success) {
            console.log('\nSTATUS: FIXED');
        } else {
            console.log('\nSTATUS: NOT FIXED');
        }
        process.exit(success ? 0 : 1);
    }
}

testBug();
