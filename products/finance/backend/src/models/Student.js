import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const Student = sequelize.define('Student', {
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
  email: {
    type: DataTypes.STRING,
    allowNull: false,
    // NOTE: No global unique:true here — uniqueness is enforced per-tenant
    // via the composite index below and the controller duplicate check.
  },
  phone: {
    type: DataTypes.STRING,
  },
  course: {
    type: DataTypes.STRING,
  },
  fees: {
    type: DataTypes.DECIMAL(10, 2),
  },
  status: {
    type: DataTypes.STRING,
    defaultValue: 'Active',
  },
  feeDueDate: { type: DataTypes.DATEONLY, allowNull: true },
  feeRemindersEnabled: { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true },
}, {
  timestamps: true,
  indexes: [
    {
      unique: true,
      fields: ['email', 'tenantId'],
      name: 'students_email_tenant_unique',
    },
  ],
});

export default Student;
