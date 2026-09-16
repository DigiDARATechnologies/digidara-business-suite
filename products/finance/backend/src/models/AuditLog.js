import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const immutable = () => { throw new Error('Audit logs are immutable.'); };
const AuditLog = sequelize.define('AuditLog', {
  id: { type: DataTypes.BIGINT, autoIncrement: true, primaryKey: true },
  tenantId: {
    type: DataTypes.INTEGER,
    allowNull: false,
    references: {
      model: 'Tenants',
      key: 'id'
    }
  },
  actorUserId: { type: DataTypes.INTEGER, allowNull: true }, actorUsername: DataTypes.STRING, actorRole: DataTypes.STRING,
  action: { type: DataTypes.STRING(80), allowNull: false }, entityType: { type: DataTypes.STRING(80), allowNull: false }, entityId: DataTypes.STRING,
  description: { type: DataTypes.STRING(500), allowNull: false }, beforeData: DataTypes.JSON, afterData: DataTypes.JSON, metadata: DataTypes.JSON,
  ipAddress: DataTypes.STRING(64), userAgent: DataTypes.STRING(500), requestId: DataTypes.UUID,
}, { timestamps: true, hooks: { beforeUpdate: immutable, beforeDestroy: immutable, beforeBulkUpdate: immutable, beforeBulkDestroy: immutable } });

export default AuditLog;
