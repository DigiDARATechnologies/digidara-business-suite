import { formatINR } from '../../finance/financeDataService.js';
import { getGroqReply } from '../chatbot/groqService.js';
import { getCoreFinanceMetrics } from './aiMetricsService.js';
import { calculateBusinessHealth } from './businessHealthService.js';
import { generateRecommendations } from './recommendationService.js';
import { analyzeTrends } from './trendAnalysisService.js';

const containsForbiddenModelContent = (text) => {
  const content = String(text || '');
  const hasNumericClaim = /\d|₹|\b(?:rs\.?|inr|rupees?|percent|percentage|zero|one|two|three|four|five|six|seven|eight|nine|ten|hundred|thousand|lakh|crore|million|billion)\b/i.test(content);
  const hasSql = /\b(?:select|insert|update|delete|drop|alter|create|truncate|merge)\b(?:\s+|\()/i.test(content);
  const exposesInternalNames = /\b(?:financeContext|verifiedContext|businessHealth|collectedRevenue|totalBilledAmount|dataLimitations)\b/i.test(content);
  return hasNumericClaim || hasSql || exposesInternalNames;
};

const buildVerifiedHeadline = (metrics, health) => [
  `Collected revenue is ${formatINR(metrics.collectedRevenue)} from total billed value of ${formatINR(metrics.totalBilledAmount)}.`,
  `Recorded expenses are ${formatINR(metrics.totalExpenses)}, net profit is ${formatINR(metrics.netProfit)}, and the deterministic business-health score is ${health.score} out of 100 (${health.status}).`,
].join(' ');

const buildFallbackNarrative = (health, recommendations) => {
  const action = recommendations[0]?.title || 'Maintain current performance';
  return `The verified finance position is classified as ${health.status.toLowerCase()}. The primary recommended action is to ${action.toLowerCase()}.`;
};

const compactContext = (metrics, trends, health, recommendations) => ({
  metrics: {
    collectedRevenue: metrics.collectedRevenue,
    totalBilledAmount: metrics.totalBilledAmount,
    totalExpenses: metrics.totalExpenses,
    netProfit: metrics.netProfit,
    profitMargin: metrics.profitMargin,
    collectionRate: metrics.collectionRate,
    outstandingAmount: metrics.outstandingAmount,
    overdueInvoiceCount: metrics.overdueInvoiceCount,
  },
  trends,
  businessHealth: { score: health.score, status: health.status },
  recommendations: recommendations.map(({ priority, category, title, suggestedAction }) => ({ priority, category, title, suggestedAction })),
  limitations: metrics.dataLimitations,
});

export const buildAiFinanceResponse = async ({
  metrics,
  trends,
  businessHealth,
  recommendations,
  userId,
  summarizeWithGroq = getGroqReply,
}) => {
  const verifiedHeadline = buildVerifiedHeadline(metrics, businessHealth);
  const fallbackNarrative = buildFallbackNarrative(businessHealth, recommendations);
  let narrative = fallbackNarrative;
  let fallbackUsed = true;

  try {
    const candidate = await summarizeWithGroq({
      message: 'Write a brief qualitative executive summary. Do not write any digits, amounts, percentages, scores, currency symbols, number words, SQL, or internal field names. Focus only on direction, risk, and the supplied recommended actions.',
      intent: 'finance_summary',
      financeContext: compactContext(metrics, trends, businessHealth, recommendations),
      userId,
    });

    // Numeric claims are always rendered by deterministic code. Rejecting numeric
    // Groq output prevents the model from changing or introducing finance values.
    if (candidate && !containsForbiddenModelContent(candidate)) {
      narrative = candidate.trim();
      fallbackUsed = false;
    }
  } catch (error) {
    fallbackUsed = true;
  }

  return {
    summary: `${verifiedHeadline} ${narrative}`,
    narrative,
    metrics,
    trends,
    businessHealth,
    recommendations,
    dataLimitations: metrics.dataLimitations,
    fallbackUsed,
  };
};

export const getAiFinanceAnalysis = async ({ snapshot, asOfDate, userId, summarizeWithGroq } = {}) => {
  const metrics = await getCoreFinanceMetrics(snapshot, { asOfDate });
  const trends = analyzeTrends(metrics);
  const businessHealth = calculateBusinessHealth(metrics);
  const recommendations = generateRecommendations(metrics, trends);

  return buildAiFinanceResponse({
    metrics,
    trends,
    businessHealth,
    recommendations,
    userId,
    summarizeWithGroq: summarizeWithGroq || getGroqReply,
  });
};
