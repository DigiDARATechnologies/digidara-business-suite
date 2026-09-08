import { DataTypes } from 'sequelize';
import sequelize from '../config/db.js';
import Account from './Account.js';
import JournalEntry from './JournalEntry.js';

const JournalLine = sequelize.define('JournalLine', {
  id: {
    type: DataTypes.INTEGER,
    autoIncrement: true,
    primaryKey: true,
  },
  journalEntryId: {
    type: DataTypes.INTEGER,
    allowNull: false,
  },
  accountId: {
    type: DataTypes.INTEGER,
    allowNull: false,
  },
  debit: {
    type: DataTypes.DECIMAL(12, 2),
    allowNull: false,
    defaultValue: 0,
  },
  credit: {
    type: DataTypes.DECIMAL(12, 2),
    allowNull: false,
    defaultValue: 0,
  },
  memo: {
    type: DataTypes.STRING,
  },
}, {
  timestamps: true,
});

JournalEntry.hasMany(JournalLine, { foreignKey: 'journalEntryId', as: 'lines' });
JournalLine.belongsTo(JournalEntry, { foreignKey: 'journalEntryId', as: 'entry' });
Account.hasMany(JournalLine, { foreignKey: 'accountId', as: 'journalLines' });
JournalLine.belongsTo(Account, { foreignKey: 'accountId', as: 'account' });

export default JournalLine;
