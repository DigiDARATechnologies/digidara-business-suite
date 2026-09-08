import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';

const JournalEntry = sequelize.define('JournalEntry', {
  id: {
    type: DataTypes.INTEGER,
    autoIncrement: true,
    primaryKey: true,
  },
  entryDate: {
    type: DataTypes.DATEONLY,
    allowNull: false,
  },
  memo: {
    type: DataTypes.STRING,
  },
  sourceType: {
    type: DataTypes.STRING,
    allowNull: false,
  },
  sourceId: {
    type: DataTypes.INTEGER,
    allowNull: false,
  },
}, {
  timestamps: true,
});

export default JournalEntry;
