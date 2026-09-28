import sequelize from '../src/config/db.js';

async function testBug() {
    let success = true;
    try {
        const [results] = await sequelize.query(`
            SELECT TABLE_NAME, COLUMN_NAME, IS_NULLABLE 
            FROM INFORMATION_SCHEMA.COLUMNS 
            WHERE TABLE_SCHEMA = 'digidara_finance' AND COLUMN_NAME = 'tenantId' AND TABLE_NAME IN ('Users', 'Clients', 'Invoices')
        `);
        console.log('Columns:');
        for (const row of results) {
            console.log(`- ${row.TABLE_NAME}.${row.COLUMN_NAME} is nullable: ${row.IS_NULLABLE}`);
            if (row.IS_NULLABLE !== 'NO') {
                console.error(`FAIL: ${row.TABLE_NAME} still allows NULL tenantId!`);
                success = false;
            }
        }
        
        // Attempt to insert an orphan client
        console.log('\nAttempting to insert orphan record...');
        try {
            await sequelize.query(`INSERT INTO Clients (id, clientName, email, createdAt, updatedAt) VALUES (9999, 'Test', 'test@test.com', NOW(), NOW())`);
            console.error('FAIL: Was able to insert an orphan client!');
            success = false;
            // clean up
            await sequelize.query(`DELETE FROM Clients WHERE id = 9999`);
        } catch (e) {
            console.log('PASS: Caught expected error on insert:', e.message);
        }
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
