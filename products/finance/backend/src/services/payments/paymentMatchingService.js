/**
 * Payment Matching Agent Service
 *
 * Runs automatically after every new payment is created.
 * Scores open invoices for the same client/student and decides:
 *   - High confidence (score >= 95): auto-link payment → invoice, update status
 *   - Medium (60–94) / Low (< 60): queue for human review
 *
 * Every decision is written to the AuditLog.
 */

import sequelize from '../../config/db.js';
import Invoice from '../../models/Invoice.js';
import PaymentMatch from '../../models/PaymentMatch.js';
import { recordAuditEvent } from '../audit/auditService.js';
import { getInvoicePaymentPosition, deriveInvoicePaymentStatus } from './paymentService.js';
import '../../models/associations.js';

// --------------------------------------------------------------------------
// Helpers
// --------------------------------------------------------------------------

const money = (v) => Math.round((Number(v) + Number.EPSILON) * 100) / 100;
const serviceError = (msg, statusCode = 400) => Object.assign(new Error(msg), { statusCode });

const OPEN_STATUSES = ['Unpaid', 'Partial', 'Overdue', 'Pending', 'partial', 'unpaid', 'overdue', 'pending'];
const HIGH_THRESHOLD = 95;
const MEDIUM_THRESHOLD = 60;

/**
 * Load all open invoices for a given clientId or studentId.
 * For student_fee payments we look for invoices belonging to the same clientId
 * if the payment carries a clientId, otherwise return empty (low-confidence guaranteed).
 */
const loadOpenInvoices = async (payment, transaction) => {
  const where = { paymentStatus: OPEN_STATUSES };
  if (payment.paymentType === 'invoice' && payment.clientId) {
    where.clientId = payment.clientId;
  } else if (payment.paymentType === 'student_fee' && payment.clientId) {
    // Student payments: try to find client invoices
    where.clientId = payment.clientId;
  } else {
    return [];
  }
  return Invoice.findAll({ where, transaction });
};

/**
 * Score a single-invoice match.
 * Returns 100 if payment amount exactly covers the invoice balance (within ±0.01),
 * otherwise 0.
 */
const scoreSingleMatch = (paymentAmount, balanceDue) => {
  const diff = Math.abs(money(paymentAmount) - money(balanceDue));
  return diff <= 0.01 ? 100 : 0;
};

/**
 * Find the best combination of 2–3 invoices whose balances sum to the payment amount.
 * Returns null if no combination found, otherwise the best combo with a score 60–94.
 */
const findCombinationMatch = (paymentAmount, positions) => {
  const amount = money(paymentAmount);
  const n = positions.length;

  // 2-invoice combinations
  for (let i = 0; i < n; i++) {
    for (let j = i + 1; j < n; j++) {
      const sum = money(positions[i].balanceDue + positions[j].balanceDue);
      if (Math.abs(sum - amount) <= 0.01) {
        return { ids: [positions[i].invoiceId, positions[j].invoiceId], score: 85 };
      }
    }
  }

  // 3-invoice combinations (capped to avoid O(n³) blowup on large sets)
  if (n <= 30) {
    for (let i = 0; i < n; i++) {
      for (let j = i + 1; j < n; j++) {
        for (let k = j + 1; k < n; k++) {
          const sum = money(positions[i].balanceDue + positions[j].balanceDue + positions[k].balanceDue);
          if (Math.abs(sum - amount) <= 0.01) {
            return { ids: [positions[i].invoiceId, positions[j].invoiceId, positions[k].invoiceId], score: 72 };
          }
        }
      }
    }
  }

  return null;
};

/**
 * Build a rich candidate list for the review UI.
 * Includes top 5 invoices closest to the payment amount by absolute balance difference.
 */
const buildCandidates = (paymentAmount, positions) => {
  return [...positions]
    .sort((a, b) => Math.abs(a.balanceDue - paymentAmount) - Math.abs(b.balanceDue - paymentAmount))
    .slice(0, 5)
    .map((pos) => ({
      invoiceId: pos.invoiceId,
      invoiceAmount: pos.invoiceAmount,
      balanceDue: pos.balanceDue,
      paymentStatus: pos.paymentStatus,
    }));
};

// --------------------------------------------------------------------------
// Main Agent Entry Point
// --------------------------------------------------------------------------

/**
 * runPaymentMatchingAgent
 *
 * Called inside the same DB transaction as the payment creation.
 * Agent errors are swallowed (logged to console) so the payment is never rolled back.
 *
 * @param {object} payment     - The newly created Sequelize Payment instance
 * @param {object} auditContext - From auditContextFromRequest(req)
 * @param {object} transaction  - Sequelize transaction
 */
export const runPaymentMatchingAgent = async (payment, auditContext, transaction) => {
  try {
    const openInvoices = await loadOpenInvoices(payment, transaction);

    // If the payment is already directly linked to a specific invoice (invoiceId set),
    // the paymentService already handled it — no further matching needed.
    if (payment.paymentType === 'invoice' && payment.invoiceId) {
      return;
    }

    // No open invoices found → low confidence, queue for review with empty candidates
    if (!openInvoices.length) {
      await PaymentMatch.create({
        paymentId: payment.id,
        matchedInvoiceId: null,
        candidateInvoiceIds: [],
        confidence: 'low',
        status: 'needs_review',
        matchedBy: null,
        agentScore: 0,
      }, { transaction });

      if (auditContext) {
        await recordAuditEvent({
          action: 'AGENT_QUEUED_FOR_REVIEW',
          entityType: 'PaymentMatch',
          entityId: payment.id,
          description: `Agent found no open invoices for payment #${payment.id}. Queued for review (low confidence).`,
          afterData: { paymentId: payment.id, confidence: 'low', reason: 'no_open_invoices' },
          metadata: { paymentId: payment.id, confidence: 'low', matchedBy: 'agent' },
          context: auditContext,
          transaction,
        });
      }
      return;
    }

    // Fetch balance positions for each open invoice
    const positions = await Promise.all(
      openInvoices.map((inv) => getInvoicePaymentPosition(inv, payment.tenantId, transaction)),
    );
    // Only consider invoices with a positive remaining balance
    const payable = positions.filter((p) => p.balanceDue > 0);
    const paymentAmount = money(payment.amount);

    // --- High-confidence: single exact match ---
    const exactMatch = payable.find((p) => scoreSingleMatch(paymentAmount, p.balanceDue) === 100);
    if (exactMatch) {
      const invoice = openInvoices.find((inv) => inv.id === exactMatch.invoiceId);

      // Link the payment to the invoice
      await payment.update({ invoiceId: exactMatch.invoiceId }, { transaction });

      // Recompute invoice status after linking
      const updatedPosition = await getInvoicePaymentPosition(invoice, payment.tenantId, transaction);
      await invoice.update({ paymentStatus: updatedPosition.paymentStatus }, { transaction });

      const matchRow = await PaymentMatch.create({
        paymentId: payment.id,
        matchedInvoiceId: exactMatch.invoiceId,
        candidateInvoiceIds: [{ invoiceId: exactMatch.invoiceId, score: 100 }],
        confidence: 'high',
        status: 'auto_matched',
        matchedBy: 'agent',
        agentScore: 100,
      }, { transaction });

      if (auditContext) {
        await recordAuditEvent({
          action: 'AGENT_AUTO_MATCHED',
          entityType: 'PaymentMatch',
          entityId: matchRow.id,
          description: `Agent auto-matched payment #${payment.id} to invoice #${exactMatch.invoiceId} (exact balance match, score 100).`,
          afterData: { paymentId: payment.id, invoiceId: exactMatch.invoiceId, confidence: 'high', status: 'auto_matched' },
          metadata: { paymentId: payment.id, invoiceId: exactMatch.invoiceId, confidence: 'high', matchedBy: 'agent', score: 100 },
          context: auditContext,
          transaction,
        });
      }
      return;
    }

    // --- Medium-confidence: combination match ---
    const combo = payable.length >= 2 ? findCombinationMatch(paymentAmount, payable) : null;
    if (combo) {
      const candidates = buildCandidates(paymentAmount, payable);
      const matchRow = await PaymentMatch.create({
        paymentId: payment.id,
        matchedInvoiceId: null,
        candidateInvoiceIds: candidates,
        confidence: 'medium',
        status: 'needs_review',
        matchedBy: null,
        agentScore: combo.score,
      }, { transaction });

      if (auditContext) {
        await recordAuditEvent({
          action: 'AGENT_QUEUED_FOR_REVIEW',
          entityType: 'PaymentMatch',
          entityId: matchRow.id,
          description: `Agent found a combination match for payment #${payment.id} (invoices ${combo.ids.join(', ')}, score ${combo.score}). Queued for review.`,
          afterData: { paymentId: payment.id, candidateIds: combo.ids, confidence: 'medium', status: 'needs_review' },
          metadata: { paymentId: payment.id, confidence: 'medium', matchedBy: 'agent', score: combo.score },
          context: auditContext,
          transaction,
        });
      }
      return;
    }

    // --- Low-confidence: no clean match ---
    const candidates = buildCandidates(paymentAmount, payable);
    const matchRow = await PaymentMatch.create({
      paymentId: payment.id,
      matchedInvoiceId: null,
      candidateInvoiceIds: candidates,
      confidence: 'low',
      status: 'needs_review',
      matchedBy: null,
      agentScore: 0,
    }, { transaction });

    if (auditContext) {
      await recordAuditEvent({
        action: 'AGENT_QUEUED_FOR_REVIEW',
        entityType: 'PaymentMatch',
        entityId: matchRow.id,
        description: `Agent could not match payment #${payment.id} to any open invoice. Queued for review (low confidence).`,
        afterData: { paymentId: payment.id, confidence: 'low', status: 'needs_review', candidateCount: candidates.length },
        metadata: { paymentId: payment.id, confidence: 'low', matchedBy: 'agent', score: 0 },
        context: auditContext,
        transaction,
      });
    }
  } catch (agentError) {
    // Agent failure must NEVER roll back the payment. Log and continue.
    console.error(`[PaymentMatchingAgent] Error while processing payment #${payment?.id}:`, agentError);
  }
};

// --------------------------------------------------------------------------
// Review Queue — Read
// --------------------------------------------------------------------------

export const getNeedsReviewQueue = async (tenantId) => {
  if (!tenantId) throw serviceError('tenantId is required.', 400);

  const { default: Client } = await import('../../models/Client.js');
  const { default: Student } = await import('../../models/Student.js');
  const { default: Payment } = await import('../../models/Payment.js');
  const { default: Invoice } = await import('../../models/Invoice.js');

  const matches = await PaymentMatch.findAll({
    where: { status: 'needs_review' },
    include: [
      {
        model: Payment,
        as: 'payment',
        where: { tenantId },
        include: [
          { model: Client, as: 'client', attributes: ['id', 'clientName', 'company'] },
          { model: Student, as: 'student', attributes: ['id', 'name', 'email'] },
        ],
      },
    ],
    order: [['createdAt', 'DESC']],
  });

  // Enrich candidate invoice info
  const allCandidateIds = [...new Set(
    matches.flatMap((m) => (m.candidateInvoiceIds || []).map((c) => c.invoiceId).filter(Boolean)),
  )];
  const invoiceMap = {};
  if (allCandidateIds.length) {
    const invoices = await Invoice.findAll({ where: { id: allCandidateIds, tenantId } });
    invoices.forEach((inv) => { invoiceMap[inv.id] = inv.toJSON(); });
  }

  return matches.map((match) => {
    const row = match.toJSON();
    row.candidates = (row.candidateInvoiceIds || []).map((c) => ({
      ...c,
      invoice: invoiceMap[c.invoiceId] || null,
    }));
    return row;
  });
};

export const getMatchForPayment = async (paymentId, tenantId) => {
  if (!tenantId) throw serviceError('tenantId is required.', 400);

  const { default: Payment } = await import('../../models/Payment.js');
  const { default: Invoice } = await import('../../models/Invoice.js');

  return PaymentMatch.findOne({
    where: { paymentId },
    include: [
      { model: Payment, as: 'payment', where: { tenantId } },
      { model: Invoice, as: 'invoice' },
    ],
  });
};

// --------------------------------------------------------------------------
// Review Actions — Write
// --------------------------------------------------------------------------

export const confirmPaymentMatch = async (matchId, confirmedInvoiceId, staffUserId, tenantId, auditContext) => {
  if (!tenantId) throw serviceError('tenantId is required.', 400);

  return sequelize.transaction(async (transaction) => {
    const match = await PaymentMatch.findByPk(matchId, { transaction, lock: transaction.LOCK.UPDATE });
    if (!match) throw serviceError('Match record not found.', 404);
    if (!['needs_review'].includes(match.status)) {
      throw serviceError(`Cannot confirm a match that is already "${match.status}".`, 409);
    }

    const { default: Payment } = await import('../../models/Payment.js');
    const { default: Invoice } = await import('../../models/Invoice.js');

    const payment = await Payment.findByPk(match.paymentId, { transaction, lock: transaction.LOCK.UPDATE });
    if (!payment) throw serviceError('Associated payment not found.', 404);

    // SECURITY: Verify the payment belongs to the caller's tenant
    if (payment.tenantId !== tenantId) {
      throw serviceError('Match record not found.', 404);
    }

    const invoice = await Invoice.findByPk(confirmedInvoiceId, { transaction, lock: transaction.LOCK.UPDATE });
    if (!invoice) throw serviceError('Invoice not found.', 404);

    // SECURITY: Verify the invoice belongs to the caller's tenant
    if (invoice.tenantId !== tenantId) {
      throw serviceError('Invoice not found.', 404);
    }

    // Link the payment → invoice
    await payment.update({ invoiceId: confirmedInvoiceId, clientId: invoice.clientId || payment.clientId }, { transaction });

    // Recompute invoice status
    const updatedPosition = await getInvoicePaymentPosition(invoice, payment.tenantId, transaction);
    await invoice.update({ paymentStatus: updatedPosition.paymentStatus }, { transaction });

    // Update match record
    const before = match.toJSON();
    await match.update({
      matchedInvoiceId: confirmedInvoiceId,
      status: 'confirmed',
      matchedBy: 'human',
      reviewedBy: staffUserId,
    }, { transaction });

    if (auditContext) {
      await recordAuditEvent({
        action: 'HUMAN_CONFIRMED_MATCH',
        entityType: 'PaymentMatch',
        entityId: match.id,
        description: `Staff confirmed payment #${payment.id} matched to invoice #${confirmedInvoiceId}.`,
        beforeData: before,
        afterData: match.toJSON(),
        metadata: { paymentId: payment.id, invoiceId: confirmedInvoiceId, confidence: match.confidence, matchedBy: 'human' },
        context: auditContext,
        transaction,
      });
    }

    return { match: match.toJSON(), invoicePosition: updatedPosition };
  });
};

export const dismissPaymentMatch = async (matchId, staffUserId, tenantId, auditContext) => {
  if (!tenantId) throw serviceError('tenantId is required.', 400);

  return sequelize.transaction(async (transaction) => {
    const match = await PaymentMatch.findByPk(matchId, { transaction, lock: transaction.LOCK.UPDATE });
    if (!match) throw serviceError('Match record not found.', 404);
    if (match.status !== 'needs_review') {
      throw serviceError(`Cannot dismiss a match that is already "${match.status}".`, 409);
    }

    // SECURITY: Verify the payment belongs to the caller's tenant
    const { default: Payment } = await import('../../models/Payment.js');
    const payment = await Payment.findByPk(match.paymentId, { transaction });
    if (!payment || payment.tenantId !== tenantId) {
      throw serviceError('Match record not found.', 404);
    }

    const before = match.toJSON();
    await match.update({ status: 'dismissed', matchedBy: 'human', reviewedBy: staffUserId }, { transaction });

    if (auditContext) {
      await recordAuditEvent({
        action: 'HUMAN_DISMISSED_MATCH',
        entityType: 'PaymentMatch',
        entityId: match.id,
        description: `Staff dismissed payment match #${match.id} for payment #${match.paymentId}.`,
        beforeData: before,
        afterData: match.toJSON(),
        metadata: { paymentId: match.paymentId, confidence: match.confidence, matchedBy: 'human' },
        context: auditContext,
        transaction,
      });
    }

    return match.toJSON();
  });
};
