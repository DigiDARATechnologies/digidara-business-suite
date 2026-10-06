import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const CompanyProfile = sequelize.define('CompanyProfile', {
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
  companyName: {
    type: DataTypes.STRING,
    allowNull: false,
    defaultValue: 'DigiDARA Technologies',
  },
  email: {
    type: DataTypes.STRING,
    allowNull: false,
    defaultValue: 'info@digidaratechnologies.com',
  },
  phone: {
    type: DataTypes.STRING,
    allowNull: true,
  },
  gst: {
    type: DataTypes.STRING,
    allowNull: true,
  },
  website: {
    type: DataTypes.STRING,
    allowNull: true,
  },
  address: {
    type: DataTypes.TEXT,
    allowNull: true,
  },
  logoDataUrl: {
    type: DataTypes.TEXT('medium'),
    allowNull: true,
  },
}, {
  timestamps: true,
});

export default CompanyProfile;
