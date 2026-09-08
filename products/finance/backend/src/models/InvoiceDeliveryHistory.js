import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const InvoiceDeliveryHistory = sequelize.define('InvoiceDeliveryHistory', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  invoiceId: { type: DataTypes.INTEGER, allowNull: false },
  deliveryType: { type: DataTypes.ENUM('Paid Invoice'), allowNull: false, defaultValue: 'Paid Invoice' },
  recipientType: { type: DataTypes.ENUM('Client', 'Student'), allowNull: false },
  recipientEmail: { type: DataTypes.STRING, allowNull: false },
  status: { type: DataTypes.ENUM('Pending', 'Sent', 'Failed'), allowNull: false, defaultValue: 'Pending' },
  sentAt: { type: DataTypes.DATE, allowNull: true },
  messageId: { type: DataTypes.STRING, allowNull: true },
  errorMessage: { type: DataTypes.STRING(500), allowNull: true },
}, { timestamps: true });

export default InvoiceDeliveryHistory;
