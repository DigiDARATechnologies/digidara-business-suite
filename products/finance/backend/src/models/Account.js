import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const Account = sequelize.define('Account', {
  id: {
    type: DataTypes.INTEGER,
    autoIncrement: true,
    primaryKey: true,
  },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  },
  name: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  code: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  type: {
    type: DataTypes.ENUM('Asset', 'Liability', 'Equity', 'Income', 'Expense'),
    allowNull: false,
  },
  isSystem: {
    type: DataTypes.BOOLEAN,
    defaultValue: false,
  },
}, {
  timestamps: true,
  indexes: [
    {
      unique: true,
      fields: ['tenantId', 'name'],
      name: 'Accounts_tenantId_name_unique'
    },
    {
      unique: true,
      fields: ['tenantId', 'code'],
      name: 'Accounts_tenantId_code_unique'
    }
  ]
});
// 
export default Account;


