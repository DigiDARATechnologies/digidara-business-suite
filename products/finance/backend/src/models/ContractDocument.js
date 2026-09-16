import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const ContractDocument = sequelize.define('ContractDocument', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  contractId: { type: DataTypes.INTEGER, allowNull: false },
  uploadedBy: { type: DataTypes.INTEGER, allowNull: true },
  documentType: { type: DataTypes.STRING, allowNull: false },
  originalFilename: { type: DataTypes.STRING, allowNull: false },
  storedFilename: { type: DataTypes.STRING, allowNull: false, unique: true },
  mimeType: { type: DataTypes.STRING, allowNull: false },
  fileSize: { type: DataTypes.BIGINT, allowNull: false },
  sha256Hash: { type: DataTypes.STRING(64), allowNull: false },
  storagePath: { type: DataTypes.STRING, allowNull: false },
  description: { type: DataTypes.TEXT, allowNull: true },
  versionNumber: { type: DataTypes.INTEGER, allowNull: true },
  contractVersionNumber: { type: DataTypes.INTEGER, allowNull: true },
}, { timestamps: true });

export default ContractDocument;
