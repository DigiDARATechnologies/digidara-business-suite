import Expense from '../../models/Expense.js'; import { postExpenseJournal } from '../finance/ledgerService.js';
export const createExpenseWithJournal = async (data, transaction) => { const expense = await Expense.create(data, { transaction }); await postExpenseJournal(expense, transaction); return expense; };
