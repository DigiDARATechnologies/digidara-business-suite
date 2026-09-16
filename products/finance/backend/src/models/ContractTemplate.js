import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const ContractTemplate = sequelize.define('ContractTemplate', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  },
  name: { type: DataTypes.STRING, allowNull: false },
  contractType: { type: DataTypes.STRING, allowNull: false },
  defaultCurrency: { type: DataTypes.STRING(3), allowNull: false, defaultValue: 'INR' },
  description: { type: DataTypes.TEXT, allowNull: true },
  terms: { type: DataTypes.TEXT, allowNull: true },
  isActive: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
}, { timestamps: true });

export default ContractTemplate;
