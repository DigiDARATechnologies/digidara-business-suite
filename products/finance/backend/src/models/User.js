import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

export const USER_ROLES = Object.freeze({
  ADMIN: 'Admin',
  USER: 'User',
});

export const SUPPORTED_USER_ROLES = Object.freeze(Object.values(USER_ROLES));
export const USER_STATUSES = Object.freeze({ ACTIVE: 'Active', DISABLED: 'Disabled' });

const User = sequelize.define('User', {
  id: {
    type: DataTypes.INTEGER,
    autoIncrement: true,
    primaryKey: true,
  },
  username: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  email: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  googleId: {
    type: DataTypes.STRING,
    allowNull: true,
    unique: true,
  },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  },
  password: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  role: {
    type: DataTypes.STRING,
    defaultValue: USER_ROLES.USER,
    validate: { isIn: [SUPPORTED_USER_ROLES] },
  },
  phone: {
    type: DataTypes.STRING,
    allowNull: true,
  },
  status: { type: DataTypes.ENUM(...Object.values(USER_STATUSES)), allowNull: false, defaultValue: USER_STATUSES.ACTIVE },
  failedLoginAttempts: {
    type: DataTypes.INTEGER,
    allowNull: false,
    defaultValue: 0,
  },
  lockedUntil: {
    type: DataTypes.DATE,
    allowNull: true,
  },
}, {
  timestamps: true,
  indexes: [
    {
      unique: true,
      fields: ['tenantId', 'email'],
    },
  ],
});

export default User;
