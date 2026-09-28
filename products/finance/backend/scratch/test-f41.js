import sequelize from '../src/config/db.js';

async function testBug() {
    let success = true;
    try {
        const columnsToCheck = [
            { table: 'Clients', column: 'amount' },
            { table: 'Expenses', column: 'amount' },
            { table: 'Students', column: 'fees' },
            { table: 'SaaSPlans', column: 'price' }
        ];

        for (const { table, column } of columnsToCheck) {
            const [results] = await sequelize.query(`
                SELECT COLUMN_TYPE 
                FROM INFORMATION_SCHEMA.COLUMNS 
                WHERE TABLE_SCHEMA = 'digidara_finance' 
                  AND TABLE_NAME = '${table}' 
                  AND COLUMN_NAME = '${column}'
            `);
            
            const type = results[0]?.COLUMN_TYPE;
            console.log(`${table}.${column} is type: ${type}`);
            
            if (type !== 'decimal(12,2)') {
                console.error(`FAIL: ${table}.${column} is still ${type}`);
                success = false;
            }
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
