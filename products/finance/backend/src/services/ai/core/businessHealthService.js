const clamp = (value, minimum = 0, maximum = 100) => Math.min(Math.max(Number(value) || 0, minimum), maximum);
const round = (value) => Math.round((value + Number.EPSILON) * 100) / 100;
const hasValue = (value) => Number.isFinite(Number(value));

const getStatus = (score) => {
  if (score >= 85) return 'Excellent';
  if (score >= 70) return 'Good';
  if (score >= 50) return 'Needs Attention';
  return 'Critical';
};

const hasMeaningfulFinanceData = (metrics) => (
  Number(metrics.totalBilledAmount || 0) > 0
  || Number(metrics.collectedRevenue || 0) > 0
  || Number(metrics.totalExpenses || 0) > 0
  || Number(metrics.outstandingAmount || 0) > 0
);

const marginHealth = (profitMargin) => {
  const margin = Number(profitMargin || 0);
  if (margin >= 30) return 100;
  if (margin >= 0) return 55 + ((margin / 30) * 45);
  if (margin >= -50) return ((margin + 50) / 50) * 55;
  return 0;
};

const expenseDiscipline = (expenseToRevenueRatio, hasRevenue, hasExpenses) => {
  if (!hasRevenue && !hasExpenses) return null;
  if (!hasRevenue && hasExpenses) return 0;

  const ratio = Number(expenseToRevenueRatio || 0);
  if (ratio <= 40) return 100;
  if (ratio <= 80) return 100 - ((ratio - 40) / 40) * 40;
  if (ratio <= 120) return 60 - ((ratio - 80) / 40) * 40;
  return 0;
};

const trendHealth = (metrics) => {
  const revenueTrendAvailable = metrics.hasPreviousRevenuePeriod === true && hasValue(metrics.revenueGrowthRate);
  const expenseTrendAvailable = metrics.hasPreviousExpensePeriod === true && hasValue(metrics.expenseGrowthRate);

  if (!revenueTrendAvailable && !expenseTrendAvailable) {
    return {
      value: null,
      points: 5,
      limitation: 'Prior valid revenue and expense periods are unavailable; neutral trend points were used.',
    };
  }

  const scores = [];
  if (revenueTrendAvailable) scores.push(clamp(50 + Number(metrics.revenueGrowthRate)));
  if (expenseTrendAvailable) scores.push(clamp(50 - Number(metrics.expenseGrowthRate)));
  const value = scores.reduce((sum, item) => sum + item, 0) / scores.length;

  return {
    value: round(value),
    points: round(value * 0.10),
    limitation: revenueTrendAvailable && expenseTrendAvailable
      ? null
      : 'Only one prior valid comparison period is available; trend confidence is partial.',
  };
};

const riskAdjustment = (metrics) => {
  let penalty = 0;
  const reasons = [];

  if (Number(metrics.netProfit || 0) < 0) {
    penalty += Number(metrics.expenseToRevenueRatio || 0) > 120 ? 8 : 5;
    reasons.push('Recorded expenses are higher than collected revenue.');
  }

  if (Number(metrics.overdueInvoiceCount || 0) > 0) {
    penalty += Number(metrics.overdueRatio || 0) >= 25 ? 7 : 4;
    reasons.push('Overdue invoices are present.');
  }

  if (Number(metrics.totalBilledAmount || 0) > 0 && Number(metrics.outstandingAmount || 0) > Number(metrics.totalBilledAmount || 0) * 0.35) {
    penalty += 5;
    reasons.push('Outstanding billed value is high compared with total billed value.');
  }

  return {
    points: -round(clamp(penalty, 0, 15)),
    reasons,
  };
};

export const calculateBusinessHealth = (metrics) => {
  /*
   * Exact 100-point formula before risk adjustment:
   * collection performance = collectionRate health * 0.25
   * profitability quality = margin health * 0.25
   * cash availability = inverse outstanding pressure * 0.15
   * overdue control = inverse overdue invoice ratio * 0.15
   * expense discipline = expense-to-revenue health * 0.10
   * operating trend = revenue growth and expense growth health * 0.10
   *
   * A risk adjustment of up to 15 points is then subtracted for losses, overdue
   * invoices, and high outstanding exposure. No model-generated numbers are used.
   */
  const hasData = hasMeaningfulFinanceData(metrics);
  const hasRevenue = Number(metrics.collectedRevenue || 0) > 0;
  const hasExpenses = Number(metrics.totalExpenses || 0) > 0;
  const outstandingPressure = Number(metrics.totalBilledAmount || 0) > 0
    ? clamp((Number(metrics.outstandingAmount || 0) / Number(metrics.totalBilledAmount || 0)) * 100)
    : null;
  const expenseScore = expenseDiscipline(metrics.expenseToRevenueRatio, hasRevenue, hasExpenses);
  const trend = trendHealth(metrics);
  const adjustment = riskAdjustment(metrics);

  if (!hasData) {
    return {
      score: 0,
      status: 'Critical',
      components: {
        collectionRate: { value: null, weight: 25, points: 0, limitation: 'No billed value is available.' },
        profitMargin: { value: null, weight: 25, points: 0, limitation: 'No collected revenue is available.' },
        outstandingPressure: { value: null, weight: 15, points: 0, limitation: 'No billed or outstanding value is available.' },
        overdueInvoiceRatio: { value: null, weight: 15, points: 0, limitation: 'No invoice base is available.' },
        expenseDiscipline: { value: null, weight: 10, points: 0, limitation: 'No revenue or expense activity is available.' },
        operatingTrend: { value: null, weight: 10, points: 0, limitation: 'Trend cannot be calculated until finance activity exists.' },
        riskAdjustment: { value: 0, weight: -15, points: 0, reasons: [] },
      },
      explanation: 'Business health is critical because there is not enough finance activity to predict a reliable operating position. Add invoices, collections, and expenses to unlock a meaningful score.',
    };
  }

  const collection = round(clamp(metrics.collectionRate) * 0.25);
  const profitabilityScore = marginHealth(metrics.profitMargin);
  const profitability = round(profitabilityScore * 0.25);
  const cashAvailability = round((100 - clamp(outstandingPressure ?? 100)) * 0.15);
  const overdueControl = round((100 - clamp(metrics.overdueRatio)) * 0.15);
  const expenseControl = round((expenseScore ?? 50) * 0.10);
  const scoreBeforeRisk = collection + profitability + cashAvailability + overdueControl + expenseControl + trend.points;
  const score = round(clamp(scoreBeforeRisk + adjustment.points));
  const status = getStatus(score);

  return {
    score,
    status,
    components: {
      collectionRate: { value: metrics.collectionRate, weight: 25, points: collection },
      profitMargin: { value: metrics.profitMargin, weight: 25, points: profitability, normalizedValue: round(profitabilityScore) },
      outstandingPressure: { value: outstandingPressure, weight: 15, points: cashAvailability },
      overdueInvoiceRatio: { value: metrics.overdueRatio, weight: 15, points: overdueControl },
      expenseDiscipline: {
        value: metrics.expenseToRevenueRatio,
        weight: 10,
        points: expenseControl,
        normalizedValue: expenseScore === null ? null : round(expenseScore),
        limitation: expenseScore === null ? 'No revenue or expense activity is available; neutral expense discipline points were used.' : null,
      },
      operatingTrend: {
        value: trend.value,
        weight: 10,
        points: trend.points,
        limitation: trend.limitation,
      },
      riskAdjustment: {
        value: adjustment.points,
        weight: -15,
        points: adjustment.points,
        reasons: adjustment.reasons,
      },
    },
    explanation: `Business health is ${status.toLowerCase()} with a deterministic score of ${score} out of 100. The prediction is based on collection performance, profitability quality, cash availability, overdue control, expense discipline, operating trend, and risk adjustments for losses or overdue exposure.`,
  };
};
