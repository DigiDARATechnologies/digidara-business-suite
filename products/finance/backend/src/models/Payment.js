import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const Payment = sequelize.define('Payment', {
  id: { type: DataTypes.INTEGER, autoIncrement: true, primaryKey: true },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  },
  invoiceId: { type: DataTypes.INTEGER, allowNull: true },
  studentId: { type: DataTypes.INTEGER, allowNull: true },
  clientId: { type: DataTypes.INTEGER, allowNull: true },
  paymentType: { type: DataTypes.ENUM('invoice', 'student_fee'), allowNull: false },
  amount: {
    type: DataTypes.DECIMAL(12, 2),
    allowNull: false,
    validate: { min: 0.01 },
  },
  paymentDate: { type: DataTypes.DATE, allowNull: false },
  paymentMethod: { type: DataTypes.ENUM('Cash', 'UPI', 'Bank Transfer', 'Card', 'Cheque', 'Other'), allowNull: false },
  referenceNumber: { type: DataTypes.STRING, allowNull: true },
  notes: { type: DataTypes.TEXT, allowNull: true },
  status: { type: DataTypes.ENUM('completed', 'reversed'), allowNull: false, defaultValue: 'completed' },
  recordedBy: { type: DataTypes.INTEGER, allowNull: true },
  idempotencyKey: { type: DataTypes.STRING(128), allowNull: true },
  requestFingerprint: { type: DataTypes.STRING(64), allowNull: true },
}, {
  indexes: [
    { unique: true, fields: ['tenantId', 'idempotencyKey'], name: 'payments_tenant_idempotency_key_uq' }
  ],
  timestamps: true,
  validate: {
    validPaymentTarget() {
      const invoiceTarget = this.paymentType === 'invoice' && this.invoiceId && !this.studentId;
      const clientTarget = this.paymentType === 'invoice' && this.clientId && !this.studentId;
      const studentTarget = this.paymentType === 'student_fee' && this.studentId && !this.invoiceId;
      if (!invoiceTarget && !clientTarget && !studentTarget) throw new Error('Payment must reference exactly one valid target matching paymentType.');
    },
  },
});

export default Payment;
