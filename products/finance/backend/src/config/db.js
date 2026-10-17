import { Sequelize } from 'sequelize';
import dotenv from 'dotenv';
import path from 'path';
import { fileURLToPath } from 'url';

// Keep database configuration aligned with the backend server environment.
dotenv.config({ path: path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../.env') });

// Initialize Sequelize instance with connection parameters
const sequelize = new Sequelize(
  process.env.DB_NAME,
  process.env.DB_USER,
  process.env.DB_PASSWORD,
  {
    host: process.env.DB_HOST,
    port: process.env.DB_PORT,
    dialect: 'mysql',
    logging: false, // Disable logging of raw SQL queries in console
  }
);

export const connectDB = async () => {
  try {
    // Authenticate verifies the connection to the database
    await sequelize.authenticate();
    console.log('MySQL Connected Successfully');
  } catch (error) {
    throw new Error(`Unable to connect to MySQL: ${error.message}`);
  }
};

export default sequelize;
export { sequelize };
