// controllers/expenseController.js
// PURPOSE: Full CRUD for Expense records with validation and centralized error handling.

import Expense from '../../models/Expense.js';
import ExpenseExtraction from '../../models/ExpenseExtraction.js';
import JournalEntry from '../../models/JournalEntry.js';
import JournalLine from '../../models/JournalLine.js';
import SubscriptionPayment from '../../models/SubscriptionPayment.js';
import asyncHandler from '../../middleware/asyncHandler.js';
import { tenantFindAll, tenantFind, ensureTenantOwnership } from '../../utils/tenantHelpers.js';
import sequelize from '../../config/db.js';
import { Op } from 'sequelize';

import { createExpenseWithJournal } from '../../services/expenses/expensePersistenceService.js';
import EntitlementService from '../../services/saas/entitlementService.js';
import { auditContextFromRequest, recordAuditEvent } from '../../services/audit/auditService.js';
import {
  runSubscriptionExpiryAgent,
  getExpiringSubscriptions,
} from '../../services/expenses/subscriptionExpiryService.js';
import { normalizeDateOnly } from '../../utils/dateOnly.js';

const normalizeExpenseDates = (body, currentExpense = null) => {
  try {
    const expenseDate = body.expenseDate === undefined && currentExpense
      ? currentExpense.expenseDate
      : normalizeDateOnly(body.expenseDate, 'Expense date');
    const isSubscription = body.isSubscription === undefined && currentExpense
      ? Boolean(currentExpense.isSubscription)
      : Boolean(body.isSubscription);
    const suppliedExpiryDate = isSubscription
      ? (body.expiryDate === undefined && currentExpense
        ? normalizeDateOnly(currentExpense.expiryDate, 'Subscription expiry date')
        : normalizeDateOnly(body.expiryDate, 'Subscription expiry date'))
      : null;

    if (isSubscription && !suppliedExpiryDate) {
      throw new Error('Subscription Expiry Date is required for recurring subscriptions.');
    }

    return {
      category: body.category,
      expenseType: body.expenseType,
      amount: body.amount,
      description: body.description,
      expenseDate: expenseDate || new Date().toISOString().split('T')[0],
      isSubscription,
      expiryDate: isSubscription ? suppliedExpiryDate : null,
      ...(!isSubscription ? { lastExpiryReminderSentAt: null } : {}),
    };
  } catch (error) {
    error.statusCode = 400;
    throw error;
  }
};

// @desc  Create a new expense
// @route POST /api/expenses
export const createExpense = asyncHandler(async (req, res) => {
  const { category, expenseType, amount } = req.body;

  if (!category) {
    res.status(400);
    throw new Error('Category is required.');
  }
  if (!amount || Number(amount) <= 0) {
    res.status(400);
    throw new Error('Amount must be a positive number.');
  }
  if (!['Direct', 'Indirect'].includes(expenseType)) {
    res.status(400);
    throw new Error('Expense type must be Direct or Indirect.');
  }
  let expenseData;
  try {
    expenseData = normalizeExpenseDates(req.body);
  } catch (error) {
    res.status(error.statusCode || 400);
    throw error;
  }

  const expense = await sequelize.transaction(async (transaction) => {
    expenseData.tenantId = req.user.tenantId;
    const createdExpense = await createExpenseWithJournal(expenseData, transaction);
    
    const { periodStart, periodEnd } = EntitlementService.getPeriodBounds('expenses');
    await EntitlementService.incrementUsage(req.user.tenantId, 'expenses', 1, periodStart, periodEnd, transaction);

    await recordAuditEvent({ action: 'EXPENSE_CREATED', entityType: 'Expense', entityId: createdExpense.id, description: 'Expense created.', afterData: createdExpense, context: auditContextFromRequest(req), transaction });
    return createdExpense;
  });

  const responseExpense = expense.toJSON ? expense.toJSON() : expense;
  if (req.entitlementWarning) responseExpense.warning = req.entitlementWarning;

  res.status(201).json(responseExpense);
});

// @desc  Get all expenses
// @route GET /api/expenses
export const getExpenses = asyncHandler(async (req, res) => {
  const expenses = await tenantFindAll(Expense, req.user?.tenantId);
  res.status(200).json(expenses);
});

// @desc  Get single expense by ID
// @route GET /api/expenses/:id
export const getExpenseById = asyncHandler(async (req, res) => {
  const expense = await tenantFind(Expense, req.params.id, req.user?.tenantId);
  if (!expense) {
    res.status(404);
    throw new Error('Expense not found.');
  }
  res.status(200).json(expense);
});

// @desc  Update an expense
// @route PUT /api/expenses/:id
export const updateExpense = asyncHandler(async (req, res) => {
  const { expenseType, amount } = req.body;

  const expense = await tenantFind(Expense, req.params.id, req.user?.tenantId);
  if (!expense) {
    res.status(404);
    throw new Error('Expense not found.');
  }

  if (amount !== undefined && Number(amount) <= 0) {
    res.status(400);
    throw new Error('Amount must be a positive number.');
  }
  if (expenseType !== undefined && !['Direct', 'Indirect'].includes(expenseType)) {
    res.status(400);
    throw new Error('Expense type must be Direct or Indirect.');
  }

  let expenseData;
  try {
    expenseData = normalizeExpenseDates(req.body, expense);
  } catch (error) {
    res.status(error.statusCode || 400);
    throw error;
  }

  const before = expense.toJSON();
  
  // SECURITY: Prevent mass assignment of tenantId
  delete expenseData.tenantId;

  await sequelize.transaction(async (transaction) => {
    await expense.update(expenseData, { transaction });
    await recordAuditEvent({ action: 'EXPENSE_UPDATED', entityType: 'Expense', entityId: expense.id, description: 'Expense updated.', beforeData: before, afterData: expense, context: auditContextFromRequest(req), transaction });
  });
  res.status(200).json({ message: 'Expense updated successfully', expense });
});

// @desc  Delete an expense
// @route DELETE /api/expenses/:id
export const deleteExpense = asyncHandler(async (req, res) => {
  const deletionReason = String(req.body?.reason || '').trim();
  if (!deletionReason) {
    res.status(400);
    throw new Error('Deletion reason is required.');
  }
  const expense = await tenantFind(Expense, req.params.id, req.user?.tenantId);
  if (!expense) {
    res.status(404);
    throw new Error('Expense not found or does not belong to tenant');
  }
  // Verify ownership (tenantId already matched by tenantFind, but keep for explicitness)
  ensureTenantOwnership(expense, req.user?.tenantId);
  await sequelize.transaction(async (transaction) => {
    const linkedExtractions = await ExpenseExtraction.findAll({ where: { approvedExpenseId: expense.id }, transaction });
    const subscriptionPayments = await SubscriptionPayment.findAll({ where: { expenseId: expense.id }, transaction });
    const journalEntries = await JournalEntry.findAll({ where: { sourceType: 'Expense', sourceId: expense.id }, transaction });
    const journalEntryIds = journalEntries.map((entry) => entry.id);

    if (linkedExtractions.length) {
      await ExpenseExtraction.update({ approvedExpenseId: null }, { where: { approvedExpenseId: expense.id }, transaction });
    }
    if (subscriptionPayments.length) {
      await SubscriptionPayment.destroy({ where: { expenseId: expense.id }, transaction });
    }
    let journalLinesRemoved = 0;
    if (journalEntryIds.length) {
      journalLinesRemoved = await JournalLine.destroy({ where: { journalEntryId: { [Op.in]: journalEntryIds } }, transaction });
      await JournalEntry.destroy({ where: { id: { [Op.in]: journalEntryIds } }, transaction });
    }
    await expense.destroy({ transaction });
    await recordAuditEvent({
      action: 'EXPENSE_DELETED',
      entityType: 'Expense',
      entityId: expense.id,
      description: 'Expense deleted with linked finance records cleared.',
      beforeData: expense,
      metadata: {
        deletionReason,
        linkedInformation: {
          approvedBillUploads: linkedExtractions.length,
          subscriptionPayments: subscriptionPayments.length,
          journalEntries: journalEntries.length,
          journalLinesRemoved,
        },
      },
      context: auditContextFromRequest(req),
      transaction,
    });
  });
  res.status(200).json({ message: 'Expense deleted successfully' });
});

// @desc  Get expiring subscriptions for alert banner
// @route GET /api/expenses/expiring-soon
export const getExpiringSubscriptionsHandler = asyncHandler(async (req, res) => {
  const subscriptions = await getExpiringSubscriptions({ tenantId: req.user.tenantId });
  res.status(200).json({ subscriptions });
});

// @desc  Trigger subscription expiry agent check manually
// @route POST /api/expenses/check-expiries
export const triggerSubscriptionExpiryHandler = asyncHandler(async (req, res) => {
  const summary = await runSubscriptionExpiryAgent('human', auditContextFromRequest(req), { tenantId: req.user.tenantId });
  res.status(200).json({ message: 'Subscription expiry agent check complete', summary });
});
