import Account from '../../models/Account.js';
import JournalEntry from '../../models/JournalEntry.js';
import JournalLine from '../../models/JournalLine.js';

const SYSTEM_ACCOUNTS = {
  accountsReceivable: { code: '1100', name: 'Accounts receivable', type: 'Asset' },
  bankCash: { code: '1000', name: 'Bank and cash', type: 'Asset' },
  serviceIncome: { code: '4000', name: 'Service income', type: 'Income' },
  operatingExpense: { code: '5000', name: 'Operating expense', type: 'Expense' },
};

const getSystemAccount = async (account, tenantId, transaction) => {
  const [record] = await Account.findOrCreate({
    where: { code: account.code, tenantId },
    defaults: { ...account, tenantId, isSystem: true },
    transaction,
  });
  return record;
};

const createBalancedEntry = async ({ entryDate, memo, sourceType, sourceId, tenantId, lines }, transaction) => {
  const debitTotal = lines.reduce((sum, line) => sum + Number(line.debit || 0), 0);
  const creditTotal = lines.reduce((sum, line) => sum + Number(line.credit || 0), 0);

  if (debitTotal !== creditTotal) {
    throw new Error('Journal entry must be balanced.');
  }

  const entry = await JournalEntry.create({ entryDate, memo, sourceType, sourceId, tenantId }, { transaction });
  await JournalLine.bulkCreate(lines.map((line) => ({
    ...line,
    journalEntryId: entry.id,
  })), { transaction });

  return entry;
};

export const postInvoiceJournal = async (invoice, transaction) => {
  const amount = Number(invoice.amount || 0);
  if (!amount) return null;

  const receivable = await getSystemAccount(SYSTEM_ACCOUNTS.accountsReceivable, invoice.tenantId, transaction);
  const income = await getSystemAccount(SYSTEM_ACCOUNTS.serviceIncome, invoice.tenantId, transaction);

  return createBalancedEntry({
    entryDate: invoice.issueDate || new Date(),
    memo: `Invoice ${invoice.invoiceNumber}`,
    sourceType: 'Invoice',
    sourceId: invoice.id,
    tenantId: invoice.tenantId,
    lines: [
      { accountId: receivable.id, debit: amount, credit: 0, memo: 'Accounts receivable' },
      { accountId: income.id, debit: 0, credit: amount, memo: 'Service income' },
    ],
  }, transaction);
};

export const postExpenseJournal = async (expense, transaction) => {
  const amount = Number(expense.amount || 0);
  if (!amount) return null;

  const expenseAccount = await getSystemAccount(SYSTEM_ACCOUNTS.operatingExpense, expense.tenantId, transaction);
  const bankCash = await getSystemAccount(SYSTEM_ACCOUNTS.bankCash, expense.tenantId, transaction);

  return createBalancedEntry({
    entryDate: expense.expenseDate || new Date(),
    memo: `Expense ${expense.category}`,
    sourceType: 'Expense',
    sourceId: expense.id,
    tenantId: expense.tenantId,
    lines: [
      { accountId: expenseAccount.id, debit: amount, credit: 0, memo: expense.description || expense.category },
      { accountId: bankCash.id, debit: 0, credit: amount, memo: 'Bank and cash' },
    ],
  }, transaction);
};
