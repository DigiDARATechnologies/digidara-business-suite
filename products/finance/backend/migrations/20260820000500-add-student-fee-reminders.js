const hasColumn = async (qi, table, column) => Object.hasOwn(await qi.describeTable(table), column);
export const up = async (qi, DataTypes) => {
  if (!await hasColumn(qi, 'Students', 'feeDueDate')) await qi.addColumn('Students', 'feeDueDate', { type: DataTypes.DATEONLY, allowNull: true });
  if (!await hasColumn(qi, 'Students', 'feeRemindersEnabled')) await qi.addColumn('Students', 'feeRemindersEnabled', { type: DataTypes.BOOLEAN, allowNull: false, defaultValue: true });
  await qi.addIndex('Students', ['status', 'feeDueDate'], { name: 'students_status_fee_due_idx' }).catch((error) => { if (!/already exists|duplicate/i.test(error.message)) throw error; });
};
export const down = async (qi) => { await qi.removeIndex('Students', 'students_status_fee_due_idx').catch(() => {}); if (await hasColumn(qi, 'Students', 'feeRemindersEnabled')) await qi.removeColumn('Students', 'feeRemindersEnabled'); if (await hasColumn(qi, 'Students', 'feeDueDate')) await qi.removeColumn('Students', 'feeDueDate'); };
