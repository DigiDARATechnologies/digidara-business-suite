export const buildManagementBrief = (report) => {
  const { sections } = report;
  const collectionsNeedAttention = sections.collectionAnalysis.outstandingAmount > 0;
  const profitable = sections.profitability.netProfit >= 0;
  const affectedInvoices = sections.collectionAnalysis.unpaidInvoiceCount
    + sections.collectionAnalysis.pendingInvoiceCount
    + sections.collectionAnalysis.overdueInvoiceCount;

  const headline = profitable
    ? collectionsNeedAttention
      ? "Profitability remained positive, but invoice collections require attention."
      : "The period remained profitable with collections under control."
    : "Recorded expenses exceeded collected revenue and require management attention.";

  const findings = [
    profitable
      ? "Collected revenue remained above recorded expenses."
      : "Recorded expenses were higher than collected revenue.",
    affectedInvoices > 0
      ? `${affectedInvoices} invoice${affectedInvoices === 1 ? " requires" : "s require"} payment follow-up.`
      : "No unpaid, pending, or overdue invoice is recorded for this period.",
    sections.revenueAnalysis.direction === "insufficient_data"
      ? "A reliable period-to-period revenue comparison is not yet available."
      : sections.revenueAnalysis.summary,
  ].slice(0, 3);

  return {
    headline,
    findings,
    whyItMatters: collectionsNeedAttention
      ? "Uncollected billed value limits cash available for operations."
      : profitable
        ? "Healthy collections and cost discipline protect operating flexibility."
        : "Sustained losses reduce the cash available for normal operations.",
    recommendedDecision: sections.recommendations[0]?.suggestedAction
      || "Continue monitoring collections, expenses, and profitability.",
    confidence: report.dataLimitations.length
      ? "Current totals verified · Historical movement limited"
      : "Current totals and available comparisons verified",
  };
};
