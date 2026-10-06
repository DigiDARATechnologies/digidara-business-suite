import React, { useCallback, useState } from "react";
import { useNavigate } from "react-router-dom";
import html2canvas from "html2canvas";
import jsPDF from "jspdf";
import { FiBarChart2, FiChevronDown, FiDownload, FiEye, FiFileText, FiRefreshCw, FiX } from "react-icons/fi";
import { generateAiReport } from "../services/aiReportService";
import AIExplainabilityDrawer from "./AIExplainabilityDrawer";
import AIReportPreview from "./AIReportPreview";
import FormalReportModal from "./FormalReportModal";
import ManagementDecisionPanel from "./ManagementDecisionPanel";
import ReportAnalysisTabs from "./ReportAnalysisTabs";
import ReportMetricStrip from "./ReportMetricStrip";
import DataConfidenceBar from "./DataConfidenceBar";
import { buildManagementBrief } from "./reportPresentationUtils";

const now = new Date();
const currentMonth = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
const money = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

const formalReportText = (report) => {
  const s = report.sections || {};
  const financialPosition = s.financialPosition || {};
  const expenseAnalysis = s.expenseAnalysis || {};
  const profitability = s.profitability || {};
  const collectionAnalysis = s.collectionAnalysis || {};
  const businessHealth = s.businessHealth || {};
  const risks = Array.isArray(s.risks) ? s.risks : [];
  const opportunities = Array.isArray(s.opportunities) ? s.opportunities : [];
  const recommendations = Array.isArray(s.recommendations) ? s.recommendations : [];
  const limitations = Array.isArray(report.dataLimitations) ? report.dataLimitations : [];
  return [
    `DigiDARA Verified Financial Management Report - ${report.period.label}`,
    "Generated using verified ERP records.",
    "",
    "EXECUTIVE SUMMARY",
    report.executiveSummary,
    "",
    "VERIFIED FINANCIAL POSITION",
    `Billed: ${money(financialPosition.totalBilledAmount)}`,
    `Collected: ${money(financialPosition.collectedRevenue)}`,
    `Outstanding: ${money(financialPosition.outstandingAmount)}`,
    `Expenses: ${money(expenseAnalysis.totalExpenses)}`,
    `Net profit: ${money(profitability.netProfit)}`,
    `Collection rate: ${collectionAnalysis.collectionRate ?? "N/A"}%`,
    "",
    "REVENUE AND EXPENSE ANALYSIS",
    s.revenueAnalysis?.summary || "No revenue analysis available.",
    expenseAnalysis.summary || "No expense analysis available.",
    "",
    "PROFITABILITY AND COLLECTIONS",
    profitability.summary || "No profitability analysis available.",
    collectionAnalysis.summary || "No collection analysis available.",
    "",
    "BUSINESS HEALTH",
    `${businessHealth.score ?? "N/A"}/100 - ${businessHealth.status || "Not classified"}`,
    "",
    "MANAGEMENT DECISION",
    ...(risks.length ? risks.map((item) => `Risk: ${item.title}`) : ["No threshold-based risk identified."]),
    ...opportunities.map((item) => `Opportunity: ${item.title}`),
    ...recommendations.map((item) => `Action: ${item.suggestedAction}`),
    "",
    "DATA LIMITATIONS",
    ...limitations.map((item) => `- ${item}`),
    "",
    `Report ID: ${report.reportId}`,
  ].join("\n");
};

const briefText = (report) => {
  const brief = buildManagementBrief(report);
  return [
    `Management brief - ${report.period.label}`,
    brief.headline,
    "",
    ...brief.findings.map((finding) => `- ${finding}`),
    "",
    `Why it matters: ${brief.whyItMatters}`,
    `Recommended decision: ${brief.recommendedDecision}`,
    `Confidence: ${brief.confidence}`,
  ].join("\n");
};

// html2canvas currently cannot parse CSS Color 4's oklch() syntax. Convert
// those colors to sRGB in the temporary capture clone so the PDF preserves
// the report palette instead of replacing every color with one gray fallback.
const clamp = (value) => Math.min(1, Math.max(0, value));
const srgb = (value) => {
  const linear = clamp(value);
  return Math.round(255 * (linear <= 0.0031308 ? 12.92 * linear : 1.055 * (linear ** (1 / 2.4)) - 0.055));
};

const oklchToRgb = (lightness, chroma, hue) => {
  const angle = (hue * Math.PI) / 180;
  const a = chroma * Math.cos(angle);
  const b = chroma * Math.sin(angle);
  const l = lightness + 0.3963377774 * a + 0.2158037573 * b;
  const m = lightness - 0.1055613458 * a - 0.0638541728 * b;
  const s = lightness - 0.0894841775 * a - 1.291485548 * b;
  const l3 = l ** 3;
  const m3 = m ** 3;
  const s3 = s ** 3;
  return `rgb(${srgb(4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3)}, ${srgb(-1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3)}, ${srgb(-0.0041960863 * l3 - 0.7034186147 * m3 + 1.707614701 * s3)})`;
};

const parseColorNumber = (value, percentageScale = 1) => {
  const trimmed = String(value).trim();
  return trimmed.endsWith('%') ? (Number.parseFloat(trimmed) / 100) * percentageScale : Number.parseFloat(trimmed);
};

const sanitizeUnsupportedPdfColors = (value) => String(value || '').replace(/oklch\(\s*([^\s]+)\s+([^\s]+)\s+([^\s]+)(?:\s*\/\s*[^)]+)?\s*\)/gi, (match, l, c, h) => {
  const lightness = parseColorNumber(l, 1);
  const chroma = parseColorNumber(c, 0.4);
  const hue = parseColorNumber(h, 360);
  if (![lightness, chroma, hue].every(Number.isFinite)) return 'rgb(100, 116, 139)';
  return oklchToRgb(lightness, chroma, hue);
});

const sanitizePdfCapture = (clonedDocument) => {
  clonedDocument.querySelectorAll('style').forEach((style) => {
    style.textContent = sanitizeUnsupportedPdfColors(style.textContent);
  });
  clonedDocument.querySelectorAll('link[rel="stylesheet"]').forEach((link) => {
    try {
      const sheet = link.sheet;
      const cssText = [...(sheet?.cssRules || [])].map((rule) => rule.cssText).join('\n');
      if (!cssText) return;
      const style = clonedDocument.createElement('style');
      style.textContent = sanitizeUnsupportedPdfColors(cssText);
      link.replaceWith(style);
    } catch {
      // Cross-origin stylesheets are left alone; report inline styles are still sanitized.
    }
  });
  clonedDocument.querySelectorAll('[style]').forEach((element) => {
    element.setAttribute('style', sanitizeUnsupportedPdfColors(element.getAttribute('style')));
  });
  const colorProperties = ["color", "backgroundColor", "borderColor", "borderTopColor", "borderRightColor", "borderBottomColor", "borderLeftColor", "outlineColor", "textDecorationColor", "columnRuleColor", "fill", "stroke"];
  clonedDocument.querySelectorAll('*').forEach((element) => {
    const computed = clonedDocument.defaultView?.getComputedStyle(element);
    colorProperties.forEach((property) => {
      const value = computed?.[property];
      if (value?.toLowerCase().includes('oklch')) element.style[property] = 'rgb(100, 116, 139)';
    });
  });
};

const temporarilySanitizeSourceStyles = () => {
  const changed = [];
  document.querySelectorAll('style').forEach((style) => {
    const original = style.textContent;
    const sanitized = sanitizeUnsupportedPdfColors(original);
    if (sanitized !== original) {
      style.textContent = sanitized;
      changed.push(() => { style.textContent = original; });
    }
  });
  return () => changed.reverse().forEach((restore) => restore());
};

const downloadReportPdf = async (report) => {
  const element = document.getElementById("ai-report-export-source") || document.getElementById("ai-report-preview");
  if (!element) throw new Error("The formal report source is unavailable.");
  const restoreSourceStyles = temporarilySanitizeSourceStyles();
  let canvas;
  try {
    canvas = await html2canvas(element, {
    scale: 1.35,
      useCORS: true,
      backgroundColor: "#ffffff",
      logging: false,
      onclone: sanitizePdfCapture,
    });
  } finally {
    restoreSourceStyles();
  }
  const pdf = new jsPDF({ orientation: "portrait", unit: "mm", format: "a4" });
  const pageWidth = pdf.internal.pageSize.getWidth();
  const pageHeight = pdf.internal.pageSize.getHeight();
  const margin = 12;
  const footerHeight = 9;
  const imageWidth = pageWidth - (margin * 2);
  const imageHeight = (canvas.height * imageWidth) / canvas.width;
  const printableHeight = pageHeight - (margin * 2) - footerHeight;
  const pageCount = Math.max(1, Math.ceil(imageHeight / printableHeight));
  const image = canvas.toDataURL("image/jpeg", 0.96);

  for (let page = 0; page < pageCount; page += 1) {
    if (page > 0) pdf.addPage();
    pdf.addImage(image, "JPEG", margin, margin - (page * printableHeight), imageWidth, imageHeight);
    pdf.setFillColor(255, 255, 255);
    pdf.rect(0, pageHeight - footerHeight - 1, pageWidth, footerHeight + 1, "F");
    pdf.setFontSize(8);
    pdf.setTextColor(100, 116, 139);
    pdf.text(`DigiDARA Finance - ${report.period.label}`, margin, pageHeight - 4.5);
    pdf.text(`Page ${page + 1} of ${pageCount}`, pageWidth - margin, pageHeight - 4.5, { align: "right" });
  }
  pdf.save(`DigiDARA_Verified_Financial_Report_${report.period.label.replace(/\s+/g, "_")}.pdf`);
};

export default function AIReportGenerator() {
  const navigate = useNavigate();
  const [periodType, setPeriodType] = useState("monthly");
  const [month, setMonth] = useState(currentMonth);
  const [year, setYear] = useState(String(now.getFullYear()));
  const [report, setReport] = useState(null);
  const [loading, setLoading] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [formalOpen, setFormalOpen] = useState(false);
  const [explanationOpen, setExplanationOpen] = useState(false);
  const [detailsOpen, setDetailsOpen] = useState(false);
  const [activeTab, setActiveTab] = useState("overview");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const requestReport = async () => {
    if (loading) return;
    setLoading(true);
    setError("");
    setNotice("");
    try {
      const nextReport = await generateAiReport(periodType === "monthly" ? { periodType, month } : { periodType, year: Number(year) });
      setReport(nextReport);
    } catch (requestError) {
      setError(report ? "Report could not be refreshed. You can keep viewing the previous report." : requestError.response?.data?.message || "The report could not be generated.");
    } finally {
      setLoading(false);
    }
  };

  const copyText = async (text, successMessage) => {
    try {
      let copied = false;
      // Run the synchronous path first while the click activation is still
      // alive. Awaiting Clipboard API permissions can consume that activation
      // in local/embedded browsers.
      const fallback = document.createElement("textarea");
      fallback.value = text;
      fallback.setAttribute("readonly", "");
      fallback.style.position = "fixed";
      fallback.style.left = "-9999px";
      fallback.style.top = "0";
      document.body.appendChild(fallback);
      fallback.focus();
      fallback.select();
      fallback.setSelectionRange(0, fallback.value.length);
      copied = document.execCommand("copy");
      fallback.remove();

      // Keep this fallback inside the original click event as well; some
      // browsers reject prompts after an awaited permission request.
      if (!copied && typeof window.prompt === "function") {
        window.prompt("Copy the report text below:", text);
        copied = true;
      }

      try {
        if (!copied && navigator.clipboard?.writeText) {
          await navigator.clipboard.writeText(text);
          copied = true;
        }
      } catch {
        // Use the prompt fallback below when browser permissions reject it.
      }
      if (!copied) throw new Error("Clipboard copy was rejected.");
      setError("");
      setNotice(successMessage);
    } catch {
      setError("Clipboard access was blocked. Please allow clipboard permission and try again.");
    }
  };

  const copySummary = () => copyText(briefText(report), "Management brief copied.");
  const copyFormalReport = () => copyText(formalReportText(report), "Formal report copied.");
  const askAI = (prompt) => window.dispatchEvent(new CustomEvent("digidara:open-ai-assistant", { detail: { prompt } }));

  const exportPdf = async () => {
    if (exporting) return;
    setExporting(true);
    setError("");
    setNotice("");
    try {
      await downloadReportPdf(report);
      setNotice("PDF downloaded.");
    } catch (pdfError) {
      setError(pdfError.message || "The PDF could not be created.");
    } finally {
      setExporting(false);
    }
  };

  const printReport = () => {
    const cleanup = () => document.body.classList.remove("printing-ai-report");
    document.body.classList.add("printing-ai-report");
    window.addEventListener("afterprint", cleanup, { once: true });
    window.print();
  };

  const closeFormal = useCallback(() => setFormalOpen(false), []);
  const closeExplanation = useCallback(() => setExplanationOpen(false), []);
  const closeReport = () => { setReport(null); setFormalOpen(false); setExplanationOpen(false); setDetailsOpen(false); setNotice(""); setError(""); };
  const openDataQuality = () => {
    setActiveTab("quality");
    const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.requestAnimationFrame(() => document.getElementById("tab-quality")?.scrollIntoView({ behavior: reduceMotion ? "auto" : "smooth", block: "center" }));
  };
  const emptyReport = report
    && report.sections.financialPosition.totalBilledAmount === 0
    && report.sections.expenseAnalysis.totalExpenses === 0;
  const brief = report ? buildManagementBrief(report) : null;

  return (
    <section className="ai-finance-workspace overflow-hidden rounded-[20px] border border-[#E6E8F0] bg-white shadow-sm" aria-labelledby="ai-report-generator-title">
      <div className="border-b border-slate-100 bg-[linear-gradient(135deg,#FFFFFF_0%,#F7F3FF_56%,#EEF8FF_100%)] p-4 sm:p-5">
      <div className="flex flex-col gap-4 xl:flex-row xl:items-end xl:justify-between">
        <div className="min-w-0">
          <p className="text-xs font-black uppercase tracking-[0.13em] text-violet-700">Verified Financial Report</p>
          <h2 id="ai-report-generator-title" className="mt-1 text-xl font-black text-[#172033]">Review the saved data for this period.</h2>
          <p className="mt-1 max-w-2xl text-sm text-slate-600">Generate a short management report from existing ERP records only.</p>
        </div>
        <form onSubmit={(event) => { event.preventDefault(); requestReport(); }} className="flex flex-col gap-2 sm:flex-row sm:items-end">
          <label className="text-[11px] font-black text-slate-600">Report type<select value={periodType} onChange={(event) => setPeriodType(event.target.value)} className="mt-1 block min-h-10 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 sm:w-32"><option value="monthly">Monthly</option><option value="yearly">Yearly</option></select></label>
          {periodType === "monthly" ? <label className="text-[11px] font-black text-slate-600">Reporting month<input type="month" value={month} max={currentMonth} onChange={(event) => setMonth(event.target.value)} required className="mt-1 block min-h-10 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 sm:w-44" /></label> : <label className="text-[11px] font-black text-slate-600">Reporting year<input type="number" min="2000" max={now.getFullYear()} value={year} onChange={(event) => setYear(event.target.value)} required className="mt-1 block min-h-10 w-full rounded-xl border border-slate-200 bg-white px-3 text-sm text-slate-900 sm:w-32" /></label>}
          <button type="submit" disabled={loading} className="inline-flex min-h-10 items-center justify-center gap-2 rounded-xl bg-violet-700 px-4 text-sm font-black text-white hover:bg-violet-800 disabled:cursor-wait disabled:opacity-60">{loading ? <FiRefreshCw className="animate-spin" /> : <FiFileText />}{report ? "Refresh Report" : "Generate Report"}</button>
        </form>
      </div>
      </div>

      {report && (
        <div className="flex flex-col gap-3 px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:px-5">
          <p className="text-xs text-slate-500">Selected period: <strong>{report.period.label}</strong> · Last generated: {new Date(report.generatedAt).toLocaleString("en-IN")} · Existing ERP data only · {report.fallbackUsed ? "Deterministic report" : "Management wording available"}</p>
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => setFormalOpen(true)} className="inline-flex min-h-9 items-center gap-2 rounded-xl border border-slate-200 px-3 text-xs font-black text-slate-700 hover:bg-slate-50"><FiEye /> View Full Report</button>
            <button type="button" onClick={exportPdf} disabled={exporting} className="inline-flex min-h-9 items-center gap-2 rounded-xl border border-violet-200 bg-violet-50 px-3 text-xs font-black text-violet-800 disabled:opacity-60"><FiDownload /> {exporting ? "Preparing" : "Download PDF"}</button>
            <button type="button" onClick={closeReport} className="inline-flex min-h-9 items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 text-xs font-black text-rose-700 hover:bg-rose-100"><FiX /> Close Report</button>
          </div>
        </div>
      )}

      {loading && <div className="grid gap-3 p-4 sm:p-5 lg:grid-cols-2" role="status"><span className="sr-only">Generating verified financial report</span><div className="skeleton h-40 rounded-2xl" /><div className="skeleton h-40 rounded-2xl" /></div>}
      {error && <div className="mx-4 mt-4 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 sm:mx-5" role="alert"><span>{error}</span><button type="button" onClick={requestReport} disabled={loading} className="font-black underline">Retry</button></div>}
      {notice && <p className="mx-4 mt-4 rounded-xl bg-emerald-50 px-4 py-3 text-sm font-bold text-emerald-800 sm:mx-5" role="status">{notice}</p>}

      {report && !loading && emptyReport && (
        <div className="m-4 rounded-2xl border border-blue-100 bg-blue-50 p-5 sm:m-5">
          <h3 className="font-black text-blue-950">No meaningful finance records exist for this period.</h3>
          <div className="mt-3 grid gap-2 text-sm text-blue-900 sm:grid-cols-3"><p><strong className="block text-xs uppercase tracking-wide">Records found</strong>No billed invoices or expenses</p><p><strong className="block text-xs uppercase tracking-wide">Missing data</strong>Invoice and expense activity</p><p><strong className="block text-xs uppercase tracking-wide">Suggested next step</strong>Add current records and regenerate</p></div>
          <button type="button" onClick={() => navigate("/invoice/create")} className="mt-4 rounded-xl bg-blue-700 px-4 py-2.5 text-sm font-black text-white">Create an invoice</button>
        </div>
      )}

      {report && !loading && !emptyReport && (
        <div className="space-y-4 p-4 sm:p-5">
          <ReportMetricStrip report={report} />

          <div className="grid gap-4 xl:grid-cols-[1.15fr_0.85fr]">
            <section className="rounded-[18px] border border-violet-100 bg-[#F7F3FF] p-4 sm:p-5" aria-labelledby="verified-brief-title">
              <div className="flex items-center gap-2 text-xs font-black uppercase tracking-[0.12em] text-violet-700">
                <FiBarChart2 aria-hidden="true" />
                <h3 id="verified-brief-title">Short Report Summary</h3>
              </div>
              <p className="mt-3 text-lg font-black leading-7 text-[#172033]">{brief.headline}</p>
              <div className="mt-4 grid gap-3 lg:grid-cols-3">
                {brief.findings.slice(0, 3).map((finding) => (
                  <p key={finding} className="rounded-xl border border-violet-100 bg-white/80 p-3 text-sm font-semibold leading-5 text-slate-700">{finding}</p>
                ))}
              </div>
              <div className="mt-4 rounded-xl border border-violet-100 bg-white/80 p-3">
                <p className="text-[11px] font-black uppercase tracking-wide text-slate-500">Recommended decision</p>
                <p className="mt-1 text-sm font-black leading-5 text-[#3F1D73]">{brief.recommendedDecision}</p>
              </div>
            </section>

            <ManagementDecisionPanel report={report} onAskAI={() => setExplanationOpen(true)} onOpenInvoices={() => navigate("/invoice")} />
          </div>

          <div className="rounded-[18px] border border-slate-200 bg-white">
            <button type="button" onClick={() => setDetailsOpen((current) => !current)} className="flex w-full items-center justify-between gap-3 px-4 py-3 text-left text-sm font-black text-slate-800">
              Detailed analysis and data quality
              <FiChevronDown className={detailsOpen ? "rotate-180" : ""} aria-hidden="true" />
            </button>
            {detailsOpen && (
              <div className="space-y-4 border-t border-slate-100 p-4">
                <ReportAnalysisTabs report={report} activeTab={activeTab} onTabChange={setActiveTab} onAskAI={askAI} onCopySummary={copySummary} onOpenFormal={() => setFormalOpen(true)} onOpenInvoices={() => navigate("/invoice")} />
                <DataConfidenceBar report={report} onViewQuality={openDataQuality} />
              </div>
            )}
          </div>
        </div>
      )}

      {report && <div className="ai-report-export-source" aria-hidden="true"><AIReportPreview report={report} id="ai-report-export-source" /></div>}
      <FormalReportModal open={formalOpen} report={report} onClose={closeFormal} onCopy={copyFormalReport} onDownload={exportPdf} onPrint={printReport} exporting={exporting} />
      <AIExplainabilityDrawer open={explanationOpen} onClose={closeExplanation} report={report} />
    </section>
  );
}
