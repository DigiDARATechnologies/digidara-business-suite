export const CONFIDENCE = Object.freeze({
  HIGH: 'HIGH',
  MEDIUM: 'MEDIUM',
  LIMITED: 'LIMITED',
});

export const dataConfidence = ({ hasCurrentData, hasComparableHistory = false, requiredDataMissing = false }) => {
  if (!hasCurrentData || requiredDataMissing) {
    return {
      level: CONFIDENCE.LIMITED,
      reason: requiredDataMissing
        ? 'Required transaction-level or relationship data is unavailable.'
        : 'There are not enough current verified records for a complete assessment.',
    };
  }
  if (!hasComparableHistory) {
    return {
      level: CONFIDENCE.MEDIUM,
      reason: 'Current verified records are available, but comparable history is limited.',
    };
  }
  return {
    level: CONFIDENCE.HIGH,
    reason: 'Current verified records and a comparable prior period are available.',
  };
};

export const paymentDataConfidence = (snapshot, paymentType = 'invoice') => {
  const completed = (snapshot?.payments || []).filter((payment) => payment.paymentType === paymentType && payment.status === 'completed');
  const months = new Set(completed.map((payment) => String(payment.paymentDate || '').slice(0, 7)).filter(Boolean));
  if (months.size >= 3) return { level: CONFIDENCE.HIGH, reason: 'Completed transaction-level payments span at least three recorded months.' };
  if (completed.length) return { level: CONFIDENCE.MEDIUM, reason: 'Completed transaction-level payments are available, but long-term history is still limited.' };
  const hasLegacyPaid = paymentType === 'invoice' && (snapshot?.invoices || []).some((invoice) => String(invoice.paymentStatus || '').toLowerCase() === 'paid');
  return {
    level: CONFIDENCE.LIMITED,
    reason: hasLegacyPaid
      ? 'Collection data currently relies on one or more legacy Paid invoice statuses.'
      : 'No completed transaction-level payment history is available yet.',
  };
};
