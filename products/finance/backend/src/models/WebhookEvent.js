import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const WebhookEvent = sequelize.define('WebhookEvent', {
  eventId: {
    type: DataTypes.STRING,
    primaryKey: true,
  },
  type: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  status: {
    type: DataTypes.ENUM('PENDING', 'PROCESSED', 'FAILED'),
    allowNull: false,
    defaultValue: 'PENDING',
  },
  processedAt: {
    type: DataTypes.DATE,
    allowNull: true,
  },
}, {
  tableName: 'WebhookEvents',
  timestamps: true,
});

export default WebhookEvent;
