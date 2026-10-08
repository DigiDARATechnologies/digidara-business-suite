import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

export const TENANT_STATUSES = Object.freeze({
  ACTIVE: 'Active',
  SUSPENDED: 'Suspended'
});

const Tenant = sequelize.define('Tenant', {
  id: {
    type: DataTypes.INTEGER,
    autoIncrement: true,
    primaryKey: true,
  },
  name: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  slug: {
    type: DataTypes.STRING,
    allowNull: false,
    unique: true,
  },
  providerCustomerId: {
    type: DataTypes.STRING,
    allowNull: true,
  },
  billingEmail: {
    type: DataTypes.STRING,
    allowNull: true,
  },
  status: {
    type: DataTypes.ENUM(...Object.values(TENANT_STATUSES)),
    allowNull: false,
    defaultValue: TENANT_STATUSES.ACTIVE,
  },
  studentsModuleEnabled: {
    type: DataTypes.BOOLEAN,
    allowNull: false,
    defaultValue: false,
  },
}, {
  timestamps: true,
});

export default Tenant;
