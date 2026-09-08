import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const ContractSendHistory = sequelize.define('ContractSendHistory', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  contractId: { type: DataTypes.INTEGER, allowNull: false },
  contractDocumentId: { type: DataTypes.INTEGER, allowNull: false },
  recipientEmail: { type: DataTypes.STRING, allowNull: false },
  sentBy: { type: DataTypes.INTEGER, allowNull: true },
  sentAt: { type: DataTypes.DATE, allowNull: true },
  status: { type: DataTypes.ENUM('Pending', 'Sent', 'Failed'), allowNull: false, defaultValue: 'Pending' },
  messageId: { type: DataTypes.STRING, allowNull: true },
  errorMessage: { type: DataTypes.STRING(500), allowNull: true },
}, { timestamps: true, updatedAt: false });

export default ContractSendHistory;
