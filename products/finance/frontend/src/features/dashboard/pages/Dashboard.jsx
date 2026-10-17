import React, { useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { FiArrowRight, FiClock, FiFileText, FiRepeat, FiTrendingDown, FiUsers } from "react-icons/fi";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { getStudents } from "../../students/services/studentService";
import { getClients } from "../../clients/services/clientService";
import { getInvoices } from "../../invoices/services/invoiceService";
import { getExpenses } from "../../expenses/services/expenseService";
import { getSubscriptionAnalytics } from "../../subscriptions/services/subscriptionService";
import { getStudentPaymentActivity } from "../../payments/services/paymentService";
import { getCompanyProfile } from "../../settings/services/settingsService";
import { exportManagementWorkbook } from "../../../utils/exportUtils";
import AIInsightsPanel from "../components/AIInsightsPanel";
import ChartCard from "../../../components/ui/ChartCard";
import StatusBadge from "../../../components/ui/StatusBadge";
import LoadingState from "../../../components/ui/LoadingState";
import EmptyState from "../../../components/ui/EmptyState";
import { useAuth } from "../../../context/AuthContext";

const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN")}`;
const dateLabel = (value) => value ? new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short" }) : "Not set";
const fullDateLabel = (value) => {
  const date = new Date(value);
  return value && !Number.isNaN(date.getTime())
    ? date.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" })
    : "Not set";
};
const percentLabel = (value) => `${Number(value || 0).toLocaleString("en-IN", { maximumFractionDigits: 2 })}%`;
const asText = (value, fallback = "Not recorded") => String(value ?? "").trim() || fallback;
const statusText = (value) => String(value || "").toLowerCase();
const toDateValue = (value) => {
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : new Date(value);
  // Date-only API values must be parsed as local dates. new Date("YYYY-MM-DD")
  // is UTC and can move a record into the previous/next period by timezone.
  const dateOnly = typeof value === "string" && value.match(/^(\d{4})-(\d{2})-(\d{2})$/);
  if (dateOnly) {
    const [, year, month, day] = dateOnly;
    const localDate = new Date(Number(year), Number(month) - 1, Number(day));
    return Number.isNaN(localDate.getTime()) ? null : localDate;
  }
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
};
const periodKey = (date, mode) => (
  mode === "year"
    ? String(date.getFullYear())
    : `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`
);
const periodLabel = (date, mode) => (
  mode === "year"
    ? String(date.getFullYear())
    : date.toLocaleDateString("en-IN", { month: "short", year: "numeric" })
);
const numericValue = (value) => {
  const number = Number(value);
  return Number.isFinite(number) ? number : 0;
};
const invoicePaidValue = (invoice) => {
  const paidAmount = numericValue(invoice.paidAmount);
  if (paidAmount > 0) return paidAmount;
  return statusText(invoice.paymentStatus) === "paid" ? numericValue(invoice.amount) : 0;
};
const invoiceBalanceValue = (invoice) => {
  const explicitBalance = Number(invoice.balanceDue);
  if (Number.isFinite(explicitBalance)) return Math.max(0, explicitBalance);
  return Math.max(0, numericValue(invoice.amount) - invoicePaidValue(invoice));
};
const isCancelledInvoice = (invoice) => ["cancelled", "canceled", "void"].includes(statusText(invoice.paymentStatus));
const invoiceBillableValue = (invoice) => (isCancelledInvoice(invoice) ? 0 : numericValue(invoice.amount));

export default function Dashboard() {
  const { user } = useAuth();
  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const [state, setState] = useState({ students: [], clients: [], invoices: [], expenses: [] });
  const [aiInsights, setAiInsights] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [subscriptionSummary, setSubscriptionSummary] = useState(null);
  const [studentPayments, setStudentPayments] = useState([]);
  const [movementMode, setMovementMode] = useState("month");
  const [movementFrom, setMovementFrom] = useState("");
  const [movementTo, setMovementTo] = useState("");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      setError("");
      const datasets = await Promise.allSettled([studentsModuleEnabled ? getStudents() : Promise.resolve([]), getClients(), getInvoices(), getExpenses()]);
      const [students, clients, invoices, expenses] = datasets.map((result) => (
        result.status === "fulfilled" && Array.isArray(result.value) ? result.value : []
      ));
      const failedSections = datasets.filter((result) => result.status === "rejected").length;
      setState({ students, clients, invoices, expenses });
      setError(failedSections ? `${failedSections} operational section${failedSections > 1 ? "s" : ""} could not load. Showing available records.` : "");
      setLoading(false);
    };
    load();
    getSubscriptionAnalytics().then(setSubscriptionSummary).catch(() => {});
    if (studentsModuleEnabled) getStudentPaymentActivity().then(setStudentPayments).catch(() => {});
    else setStudentPayments([]);
  }, [studentsModuleEnabled]);

  const dashboardMetrics = useMemo(() => {
    const billableInvoices = state.invoices.filter((invoice) => !isCancelledInvoice(invoice));
    const collectedRevenue = billableInvoices.reduce((sum, invoice) => sum + invoicePaidValue(invoice), 0);
    const outstandingAmount = billableInvoices.reduce((sum, invoice) => sum + invoiceBalanceValue(invoice), 0);
    const totalInvoices = billableInvoices.reduce((sum, invoice) => sum + invoiceBillableValue(invoice), 0);
    const totalExpenses = state.expenses.reduce((sum, expense) => sum + numericValue(expense.amount), 0);
    const netProfit = collectedRevenue - totalExpenses;
    return {
      collectedRevenue,
      outstandingAmount,
      totalExpenses,
      netProfit,
      collectionRate: totalInvoices > 0 ? (collectedRevenue / totalInvoices) * 100 : 0,
      profitMargin: collectedRevenue > 0 ? (netProfit / collectedRevenue) * 100 : 0,
    };
  }, [state.expenses, state.invoices]);

  const moneyMovementData = useMemo(() => {
    const allDates = [];
    state.invoices.forEach((i) => {
      const amt = invoicePaidValue(i);
      if (amt > 0 && !isCancelledInvoice(i)) {
        const d = toDateValue(i.issueDate || i.createdAt);
        if (d) allDates.push(d);
      }
    });
    state.expenses.forEach((e) => {
      const d = toDateValue(e.expenseDate || e.createdAt);
      if (d) allDates.push(d);
    });

    if (allDates.length === 0) return [];

    const maxDate = new Date(Math.max(...allDates));
    let effectiveFrom = movementMode === "custom" && movementFrom ? toDateValue(movementFrom) : null;
    let effectiveTo = movementMode === "custom" && movementTo ? toDateValue(movementTo) : null;

    if (movementMode === "month" && !effectiveFrom) {
      effectiveFrom = new Date(maxDate.getFullYear(), maxDate.getMonth() - 11, 1);
    }
    if (effectiveFrom && effectiveTo && effectiveFrom > effectiveTo) [effectiveFrom, effectiveTo] = [new Date(effectiveTo), new Date(effectiveFrom)];
    if (effectiveFrom) effectiveFrom.setHours(0, 0, 0, 0);
    if (effectiveTo) effectiveTo.setHours(23, 59, 59, 999);

    const chartMode = movementMode === "year" ? "year" : "month";
    const map = {};
    let minFiltered = null;
    let maxFiltered = null;

    const processRecord = (date, isRevenue, amount) => {
      if (!date) return;
      if (effectiveFrom && date < effectiveFrom) return;
      if (effectiveTo && date > effectiveTo) return;
      
      if (!minFiltered || date < minFiltered) minFiltered = new Date(date);
      if (!maxFiltered || date > maxFiltered) maxFiltered = new Date(date);

      const key = periodKey(date, chartMode);
      map[key] ||= { key, period: periodLabel(date, chartMode), revenue: 0, expenses: 0 };
      if (isRevenue) map[key].revenue += amount;
      else map[key].expenses += amount;
    };

    state.invoices.forEach((i) => {
      const amt = invoicePaidValue(i);
      if (amt > 0 && !isCancelledInvoice(i)) processRecord(toDateValue(i.issueDate || i.createdAt), true, amt);
    });
    state.expenses.forEach((e) => {
      processRecord(toDateValue(e.expenseDate || e.createdAt), false, numericValue(e.amount));
    });

    if (!minFiltered || !maxFiltered) return [];

    const continuousData = [];
    const current = new Date(minFiltered);
    if (chartMode === "year") {
      current.setMonth(0, 1);
      const endYear = maxFiltered.getFullYear();
      while (current.getFullYear() <= endYear) {
        const key = periodKey(current, "year");
        continuousData.push(map[key] || { key, period: periodLabel(current, "year"), revenue: 0, expenses: 0 });
        current.setFullYear(current.getFullYear() + 1);
      }
    } else {
      current.setDate(1);
      const end = new Date(maxFiltered.getFullYear(), maxFiltered.getMonth(), 1);
      while (current <= end) {
        const key = periodKey(current, "month");
        continuousData.push(map[key] || { key, period: periodLabel(current, "month"), revenue: 0, expenses: 0 });
        current.setMonth(current.getMonth() + 1);
      }
    }

    return continuousData;
  }, [movementFrom, movementMode, movementTo, state.expenses, state.invoices]);

  const recentInvoices = useMemo(() => (
    [...state.invoices]
      .sort((a, b) => new Date(b.issueDate || b.createdAt) - new Date(a.issueDate || a.createdAt))
      .slice(0, 3)
  ), [state.invoices]);

  const latestExpenses = useMemo(() => (
    [...state.expenses]
      .sort((a, b) => new Date(b.expenseDate || b.createdAt) - new Date(a.expenseDate || a.createdAt))
      .slice(0, 3)
  ), [state.expenses]);
  const completedStudentPayments = useMemo(() => (
    studentPayments.filter((payment) => payment.status === "completed")
  ), [studentPayments]);
  const studentCollectionTotal = useMemo(() => (
    completedStudentPayments.reduce((sum, payment) => sum + Number(payment.amount || 0), 0)
  ), [completedStudentPayments]);
  const dashboardCardDetails = useMemo(() => {
    const sortedInvoices = [...state.invoices].sort((a, b) => new Date(b.issueDate || b.createdAt) - new Date(a.issueDate || a.createdAt));
    const sortedExpenses = [...state.expenses].sort((a, b) => new Date(b.expenseDate || b.createdAt) - new Date(a.expenseDate || a.createdAt));
    const paidInvoices = sortedInvoices.filter((invoice) => !isCancelledInvoice(invoice) && invoicePaidValue(invoice) > 0);
    const outstandingInvoices = sortedInvoices.filter((invoice) => !isCancelledInvoice(invoice) && invoiceBalanceValue(invoice) > 0);
    const paidInvoiceRow = (invoice, tone = "text-slate-950") => ({
      id: `invoice-${invoice.id || invoice.invoiceNumber}`,
      title: asText(invoice.invoiceNumber, "Invoice"),
      subtitle: `${asText(invoice.clientName || invoice.clientCompany || invoice.studentName, "Customer")} / ${fullDateLabel(invoice.issueDate || invoice.createdAt)} / bill ${inr(invoice.amount)}`,
      amount: inr(invoicePaidValue(invoice)),
      tone,
    });
    const outstandingInvoiceRow = (invoice, tone = "text-slate-950") => ({
      id: `invoice-${invoice.id || invoice.invoiceNumber}`,
      title: asText(invoice.invoiceNumber, "Invoice"),
      subtitle: `${asText(invoice.clientName || invoice.clientCompany || invoice.studentName, "Customer")} / due ${fullDateLabel(invoice.dueDate)} / ${asText(invoice.paymentStatus, "Unpaid")}`,
      amount: inr(invoiceBalanceValue(invoice)),
      tone,
    });
    const expenseRow = (expense) => ({
      id: `expense-${expense.id || expense.category}`,
      title: asText(expense.category, "Expense"),
      subtitle: `${fullDateLabel(expense.expenseDate || expense.createdAt)} / ${asText(expense.expenseType, "Expense")} / ${asText(expense.description, "Recorded expense")}`,
      amount: inr(expense.amount),
      tone: "text-rose-700",
    });
    return {
      collected: {
        title: "Collected amount evidence",
        empty: "No collected invoice amounts are available.",
        rows: paidInvoices.map((invoice) => paidInvoiceRow(invoice, "text-emerald-700")),
      },
      outstanding: {
        title: "Outstanding balance evidence",
        empty: "No outstanding invoices are available.",
        rows: outstandingInvoices.map((invoice) => outstandingInvoiceRow(invoice, "text-amber-700")),
      },
      expenses: {
        title: "Recorded expense details",
        empty: "No expenses are available.",
        rows: sortedExpenses.map(expenseRow),
      },
      net: {
        title: "Net result evidence",
        empty: "No invoice or expense records are available.",
        rows: [
          ...paidInvoices.map((invoice) => ({ 
            ...paidInvoiceRow(invoice, "text-emerald-700"), 
            dateForSort: new Date(invoice.issueDate || invoice.createdAt).getTime(),
            amount: `+ ${inr(invoicePaidValue(invoice))}`
          })),
          ...sortedExpenses.map((expense) => ({ 
            ...expenseRow(expense), 
            dateForSort: new Date(expense.expenseDate || expense.createdAt).getTime(),
            amount: `- ${inr(expense.amount)}` 
          })),
        ].sort((a, b) => b.dateForSort - a.dateForSort),
      },
    };
  }, [state.expenses, state.invoices]);

  const handleExport = async () => {
    const companyProfile = await getCompanyProfile().catch(() => null);
    const generatedAt = new Date();
    const organizationName = asText(
      companyProfile?.companyName || companyProfile?.legalName,
      "DigiDARA Finance",
    );
    const reportPeriod = movementMode === "custom" && (movementFrom || movementTo)
      ? `${movementFrom || "Earliest available"} to ${movementTo || "Latest available"}`
      : movementMode === "year"
        ? "Year-wise dashboard view"
        : "Latest 12 months dashboard view";
    const metrics = dashboardMetrics || aiInsights?.metrics || {};
    const health = aiInsights?.health || {};
    const nextAction = aiInsights?.attentionItems?.[0] || aiInsights?.recommendedActions?.[0] || {};
    const dashboardSummary = [
      { "Metric": "AI Headline", "Value": aiInsights?.brief?.headline || health.plainLanguageStatus || "Dashboard insights are still loading." },
      { "Metric": "Collected Revenue", "Value": Number(metrics.collectedRevenue || 0) },
      { "Metric": "Outstanding Amount", "Value": Number(metrics.outstandingAmount || 0) },
      { "Metric": "Recorded Expenses", "Value": Number(metrics.totalExpenses || 0) },
      { "Metric": "Net Profit / Loss", "Value": Number(metrics.netProfit || 0) },
      { "Metric": "Collection Rate", "Value": Number(metrics.collectionRate || 0) / 100 },
      { "Metric": "Profit Margin", "Value": Number(metrics.profitMargin || 0) / 100 },
      { "Metric": "Business Health", "Value": health.hasMeaningfulData === false ? "More data needed" : `${Number(health.score || 0).toLocaleString("en-IN", { maximumFractionDigits: 1 })} / 100 - ${asText(health.status)}` },
      { "Metric": "Main Strength", "Value": `${asText(health.mainStrength?.title)} - ${asText(health.mainStrength?.value)}` },
      { "Metric": "Main Concern", "Value": `${asText(health.mainConcern?.title)} - ${asText(health.mainConcern?.value)}` },
      { "Metric": "Next Best Action", "Value": `${asText(nextAction.title, "No immediate action")} - ${asText(nextAction.suggestedAction || nextAction.reason, "Continue monitoring current records.")}` },
      { "Metric": "Verified Exposure", "Value": Number(metrics.outstandingAmount || Math.abs(metrics.netProfit || 0)) },
      { "Metric": "Active Subscriptions", "Value": Number(subscriptionSummary?.activeCount || 0) },
      { "Metric": "Renewals in 30 Days", "Value": Number(subscriptionSummary?.upcomingRenewals?.length || 0) },
      ...(studentsModuleEnabled ? [{ "Metric": "Student Collections", "Value": Number(studentCollectionTotal || 0) }] : []),
    ];

    const aiActions = [
      ...(aiInsights?.attentionItems || []),
      ...(aiInsights?.recommendedActions || []),
    ].map((item) => ({
      "Title": asText(item.title),
      "Priority": asText(item.severity || item.priority, "Low"),
      "Reason": asText(item.reason),
      "Impact": asText(item.impact || item.expectedImpact),
      "Suggested Action": asText(item.suggestedAction),
      "Action Label": asText(item.actionLabel),
      "Route": asText(item.route),
    }));

    const healthBreakdown = Object.entries(health.components || {}).map(([key, component]) => ({
      "Component": key,
      "Points": Number(component?.points || 0),
      "Weight": Number(component?.weight || 0),
      "Value": component?.value ?? "Not available",
      "Limitation": asText(component?.limitation, ""),
    }));

    const monthlyMovement = moneyMovementData.map((period) => ({
      "Period": period.period,
      "Collected Revenue": Number(period.revenue || 0),
      "Recorded Expenses": Number(period.expenses || 0),
      "Net Movement": Number(period.revenue || 0) - Number(period.expenses || 0),
    }));

    const visibleRecentInvoices = recentInvoices.map((invoice) => ({
      "Invoice Number": asText(invoice.invoiceNumber),
      "Issue Date": toDateValue(invoice.issueDate),
      "Status": asText(invoice.paymentStatus),
      "Amount": Number(invoice.amount || 0),
      "Recipient": asText(invoice.clientName || invoice.clientCompany || invoice.studentName),
    }));

    const visibleLatestExpenses = latestExpenses.map((expense) => ({
      "Category": asText(expense.category),
      "Expense Date": toDateValue(expense.expenseDate),
      "Type": asText(expense.expenseType, "Expense"),
      "Amount": Number(expense.amount || 0),
      "Description": asText(expense.description, ""),
    }));

    const subscriptionRenewals = (subscriptionSummary?.upcomingRenewals || []).map((subscription) => ({
      "Name": asText(subscription.name || subscription.subscriptionName),
      "Provider": asText(subscription.provider, ""),
      "Renewal Date": toDateValue(subscription.nextRenewalDate || subscription.renewalDate),
      "Amount": Number(subscription.amount || subscription.cost || 0),
      "Status": asText(subscription.status),
    }));

    const studentCollectionRows = studentPayments.map((payment) => ({
      "Student": asText(payment.student?.name || payment.studentName, "Student"),
      "Payment Date": toDateValue(payment.paymentDate),
      "Method": asText(payment.paymentMethod),
      "Status": asText(payment.status),
      "Invoice Number": asText(payment.invoiceNumber, ""),
      "Amount": Number(payment.amount || 0),
    }));

    const formatInvoices = state.invoices.map((inv) => ({
      "Invoice Number": asText(inv.invoiceNumber),
      "Recipient Type": studentsModuleEnabled && inv.recipientType === "student" ? "Student" : inv.recipientType ? "Customer" : "Unlinked",
      "Recipient Name": asText(inv.clientName || inv.clientCompany || inv.studentName),
      "Description": inv.items?.[0]?.description ? `${inv.items[0].description}${inv.items.length > 1 ? ` +${inv.items.length - 1} more` : ""}` : inv.description || "N/A",
      "Issue Date": toDateValue(inv.issueDate),
      "Due Date": toDateValue(inv.dueDate),
      "Status": asText(inv.paymentStatus),
      "Currency": inv.currency || "INR",
      "Amount": Number(inv.amount) || 0,
      "Paid Amount": Number(inv.paidAmount) || 0,
      "Balance Due": Number(inv.balanceDue ?? inv.amount) || 0,
    }));

    const formatStudents = state.students.map((student) => ({
      "Student Name": asText(student.name),
      "Email": asText(student.email, ""),
      "Phone": asText(student.phone, ""),
      "Course": asText(student.course, ""),
      "Fee Amount": Number(student.fees || 0),
      "Fee Due Date": toDateValue(student.feeDueDate),
      "Status": asText(student.status),
    }));
    const formatClients = state.clients.map((client) => ({
      "Client Name": asText(client.clientName || client.name),
      "Company": asText(client.company, ""),
      "Email": asText(client.email, ""),
      "Phone": asText(client.phone, ""),
      "Address": asText(client.address, ""),
      "Agreed Value": Number(client.amount || 0),
      "Status": asText(client.status),
    }));
    const formatExpenses = state.expenses.map((expense) => ({
      "Category": asText(expense.category),
      "Expense Type": asText(expense.expenseType),
      "Description": asText(expense.description, ""),
      "Expense Date": toDateValue(expense.expenseDate),
      "Amount": Number(expense.amount || 0),
      "Subscription": expense.isSubscription ? "Yes" : "No",
      "Renewal / Expiry Date": toDateValue(expense.expiryDate),
    }));

    exportManagementWorkbook({
      metadata: { organizationName, reportPeriod, generatedAt, currency: "INR" },
      sheets: [
        { sheetName: "Management Summary", title: "Finance Management Summary", data: dashboardSummary, summaryFormats: { "Collected Revenue": "currency", "Outstanding Amount": "currency", "Recorded Expenses": "currency", "Net Profit / Loss": "currency", "Collection Rate": "percentage", "Profit Margin": "percentage", "Verified Exposure": "currency", ...(studentsModuleEnabled ? { "Student Collections": "currency" } : {}) } },
        { sheetName: "AI Actions", title: "AI Actions", data: aiActions },
        { sheetName: "Health Breakdown", title: "Business Health Breakdown", data: healthBreakdown },
        { sheetName: "Money Movement", title: "Monthly Money Movement", data: monthlyMovement, currencyColumns: ["Collected Revenue", "Recorded Expenses", "Net Movement"] },
        { sheetName: "Recent Invoices", title: "Recent Invoices", data: visibleRecentInvoices, currencyColumns: ["Amount"], dateColumns: ["Issue Date"] },
        { sheetName: "Latest Expenses", title: "Latest Expenses", data: visibleLatestExpenses, currencyColumns: ["Amount"], dateColumns: ["Expense Date"] },
        { sheetName: "Subscriptions", title: "Subscription Renewals", data: subscriptionRenewals, currencyColumns: ["Amount"], dateColumns: ["Renewal Date"] },
        ...(studentsModuleEnabled ? [{ sheetName: "Student Collections", title: "Student Collections", data: studentCollectionRows, currencyColumns: ["Amount"], dateColumns: ["Payment Date"] }] : []),
        { sheetName: "Invoices", title: "Invoice Register", data: formatInvoices, currencyColumns: ["Amount", "Paid Amount", "Balance Due"], dateColumns: ["Issue Date", "Due Date"] },
        ...(studentsModuleEnabled ? [{ sheetName: "Students", title: "Student Register", data: formatStudents, currencyColumns: ["Fee Amount"], dateColumns: ["Fee Due Date"] }] : []),
        { sheetName: "Clients", title: "Client Register", data: formatClients, currencyColumns: ["Agreed Value"] },
        { sheetName: "Expenses", title: "Expense Register", data: formatExpenses, currencyColumns: ["Amount"], dateColumns: ["Expense Date", "Renewal / Expiry Date"] },
      ],
      fileName: "DigiDARA_Finance_Management_Report",
    });
  };

  const chartCaption = useMemo(() => {
    if (!aiInsights?.health?.hasMeaningfulData) return "Add more finance records to compare periods.";
    const chartNet = moneyMovementData.reduce((sum, period) => sum + (period.revenue - period.expenses), 0);
    return chartNet >= 0
      ? "Collected revenue is higher than expenses for this period."
      : "Expenses are higher than collected revenue for this period.";
  }, [aiInsights?.health?.hasMeaningfulData, moneyMovementData]);
  const hasEnoughHistory = moneyMovementData.length > 0;
  const movementTitle = movementMode === "year" ? "Yearly money movement" : movementMode === "custom" ? "Selected-period money movement" : "Monthly money movement";
  const changeMovementMode = (mode) => {
    setMovementMode(mode);
    // A period filter should not silently affect a later month/year view.
    if (mode !== "custom") {
      setMovementFrom("");
      setMovementTo("");
    }
  };
  const movementActions = (
    <div className="flex flex-wrap items-end gap-2">
      <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1">
        {[
          ["month", "Month wise"],
          ["year", "Year wise"],
          ["custom", "Period wise"],
        ].map(([mode, label]) => (
          <button
            key={mode}
            type="button"
            onClick={() => changeMovementMode(mode)}
            className={`min-h-8 rounded-lg px-3 text-xs font-black transition ${movementMode === mode ? "bg-white text-violet-800 shadow-sm" : "text-slate-500 hover:text-slate-900"}`}
          >
            {label}
          </button>
        ))}
      </div>
      {movementMode === "custom" && (
        <div className="flex flex-wrap gap-2">
          <label className="text-[10px] font-black uppercase tracking-wide text-slate-500">From<input type="date" value={movementFrom} onChange={(event) => setMovementFrom(event.target.value)} className="mt-1 h-8 rounded-lg border border-slate-200 px-2 text-xs font-semibold text-slate-700" /></label>
          <label className="text-[10px] font-black uppercase tracking-wide text-slate-500">To<input type="date" value={movementTo} onChange={(event) => setMovementTo(event.target.value)} className="mt-1 h-8 rounded-lg border border-slate-200 px-2 text-xs font-semibold text-slate-700" /></label>
        </div>
      )}
    </div>
  );

  return (
    <div className="dashboard-command-center space-y-5">
      <AIInsightsPanel onInsightsLoaded={setAiInsights} onExport={handleExport} exportDisabled={loading} detailRecords={dashboardCardDetails} metricsOverride={dashboardMetrics} />

      {error && <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800">{error}</div>}

      {loading ? (
        <LoadingState text="Loading operational finance records..." />
      ) : (
        <>
          <div className="grid items-stretch gap-4 xl:grid-cols-2">
            <section className="dashboard-light-surface dashboard-light-surface--violet flex h-full min-h-[230px] flex-col overflow-hidden rounded-[18px] border border-violet-100 bg-violet-50/60 shadow-[0_14px_34px_-26px_rgba(15,23,42,0.45)]">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
                <div className="flex items-center gap-2 text-violet-700">
                  <FiRepeat />
                  <div><p className="text-[10px] font-black uppercase tracking-[0.12em] text-violet-600">Recurring commitments</p><h2 className="text-sm font-black text-slate-950">Subscription overview</h2></div>
                </div>
                <span className="rounded-full bg-white px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-violet-700">{subscriptionSummary?.upcomingRenewals?.length || 0} renewals</span>
              </div>
              <div className="grid flex-1 gap-4 p-4 sm:grid-cols-2 sm:p-5">
                <div className="rounded-xl bg-white/80 p-4">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Active subscriptions</p>
                  <p className="num-tabular mt-2 text-3xl font-black leading-none text-slate-950">{subscriptionSummary?.activeCount || 0}</p>
                  <p className="mt-2 text-xs font-semibold text-slate-500">Recurring costs and renewal commitments.</p>
                </div>
                <div className="rounded-xl bg-white/80 p-4">
                  <p className="text-xs font-black uppercase tracking-wide text-violet-700">Renewals in 30 days</p>
                  <p className="num-tabular mt-1 text-2xl font-black text-slate-950">{subscriptionSummary?.upcomingRenewals?.length || 0}</p>
                  <p className="mt-1 text-xs font-semibold text-slate-500">Track upcoming payment exposure.</p>
                </div>
              </div>
              <div className="mt-auto border-t border-slate-100 px-4 py-3 sm:px-5">
                <Link to="/subscriptions" className="inline-flex items-center gap-2 text-xs font-black text-violet-700">View subscriptions <FiArrowRight /></Link>
              </div>
            </section>
            {studentsModuleEnabled && <section className="dashboard-light-surface dashboard-light-surface--emerald flex h-full min-h-[230px] flex-col overflow-hidden rounded-[18px] border border-emerald-100 bg-emerald-50/60 shadow-[0_14px_34px_-26px_rgba(15,23,42,0.45)]">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 px-4 py-3 sm:px-5">
                <div className="flex items-center gap-2 text-emerald-700">
                  <FiUsers />
                  <div><p className="text-[10px] font-black uppercase tracking-[0.12em] text-emerald-700">Student collections</p><h2 className="text-sm font-black text-slate-950">Fee collection overview</h2></div>
                </div>
                <span className="rounded-full bg-white px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-emerald-700">{studentPayments.length} records</span>
              </div>
              <div className="grid flex-1 gap-4 p-4 sm:grid-cols-2 sm:p-5">
                <div className="rounded-xl bg-white/80 p-4">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-500">Collected amount</p>
                  <h2 className="num-tabular mt-2 text-3xl font-black leading-none text-slate-950">{inr(studentCollectionTotal)}</h2>
                  <p className="mt-2 text-xs font-semibold text-slate-500">Student fee and linked invoice payments.</p>
                </div>
                <div className="rounded-xl bg-white/80 p-4">
                  <p className="text-xs font-black uppercase tracking-wide text-emerald-700">Payment records</p>
                  <p className="num-tabular mt-1 text-2xl font-black text-slate-950">{studentPayments.length}</p>
                  <p className="mt-1 text-xs font-semibold text-slate-500">Completed payment activity.</p>
                </div>
              </div>
              <div className="mt-auto border-t border-slate-100 px-4 py-3 sm:px-5">
                <Link to="/student-finance" className="inline-flex items-center gap-2 text-xs font-black text-emerald-700">View student finance <FiArrowRight /></Link>
              </div>
            </section>}
          </div>
          <div className="flex flex-wrap items-end justify-between gap-2 pt-1">
            <div><p className="text-[10px] font-black uppercase tracking-[0.14em] text-violet-700">Source activity</p><h2 className="mt-0.5 text-base font-black text-slate-950">Invoices, collections, and costs</h2></div>
            <p className="text-xs font-semibold text-slate-500">Quick view of the records behind the dashboard.</p>
          </div>
          <div className="grid items-start gap-5 xl:grid-cols-12">
          <ChartCard title={movementTitle} description={chartCaption} actions={movementActions} className="dashboard-light-surface xl:col-span-7">
            {hasEnoughHistory ? (
              <>
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={moneyMovementData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="period" stroke="#64748b" />
                      <YAxis stroke="#64748b" width={80} tickFormatter={(value) => new Intl.NumberFormat("en-IN", { notation: "compact", maximumFractionDigits: 1 }).format(value)} />
                      <Tooltip formatter={(value) => inr(value)} />
                      <Area type="monotone" dataKey="revenue" name="Collected revenue" stroke="#059669" fill="#D1FAE5" strokeWidth={2} />
                      <Area type="monotone" dataKey="expenses" name="Recorded expenses" stroke="#E11D48" fill="#FFE4E6" strokeWidth={2} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
                <div className="mt-3 flex flex-wrap items-center gap-3 text-xs font-semibold text-slate-500">
                  <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-emerald-500" /> Collected revenue</span>
                  <span className="inline-flex items-center gap-1.5"><span className="h-2 w-2 rounded-full bg-rose-500" /> Recorded expenses</span>
                  <span>Based on invoice issue dates, not a forecast.</span>
                </div>
              </>
            ) : (
              <div className="flex min-h-56 flex-col justify-center rounded-xl bg-slate-50 px-5 py-5 sm:flex-row sm:items-center sm:justify-between sm:gap-6">
                <div className="flex items-start gap-3"><span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-violet-50 text-violet-700"><FiClock /></span><div><h2 className="text-sm font-black text-slate-950">No movement for this view</h2><p className="mt-1 text-sm text-slate-600">Try another month, year, or selected date range. Current totals remain verified.</p></div></div>
                <details className="mt-3 shrink-0 sm:mt-0"><summary className="cursor-pointer text-xs font-black text-violet-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-violet-500">Learn about required data</summary><p className="mt-2 max-w-sm text-xs leading-5 text-slate-500">Paid invoices and recorded expenses need valid dates to appear in this movement chart.</p></details>
              </div>
            )}
          </ChartCard>

          <div className="grid gap-4 xl:col-span-5">
            <section className="dashboard-light-surface overflow-hidden rounded-[18px] border border-slate-200 bg-white shadow-sm">
              <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3"><div className="flex items-center gap-2"><FiFileText className="text-violet-700" /><div><p className="text-[10px] font-bold uppercase tracking-wide text-slate-400">Collections</p><h2 className="text-sm font-black text-slate-950">Recent invoices</h2></div></div><Link to="/invoice" className="text-xs font-black text-violet-700">View all</Link></div>
              <div>{recentInvoices.length ? recentInvoices.map((invoice) => <Link to={`/invoice/${invoice.id}`} key={invoice.id} className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 border-b border-slate-100 px-4 py-3 last:border-b-0 hover:bg-slate-50"><div className="min-w-0"><p className="truncate text-sm font-black text-slate-950">{invoice.invoiceNumber}</p><p className="mt-1 text-xs font-semibold text-slate-500">{dateLabel(invoice.issueDate)}</p></div><div className="text-right"><StatusBadge status={invoice.paymentStatus} /><p className="num-tabular mt-1 text-sm font-black text-slate-950">{inr(invoice.amount)}</p></div></Link>) : <div className="px-5 py-7"><EmptyState title="No invoices yet" description="Create an invoice to begin tracking billing activity." /></div>}</div>
            </section>

            <section className="dashboard-light-surface overflow-hidden rounded-[18px] border border-slate-200 bg-white shadow-sm">
              <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3"><div className="flex items-center gap-2"><FiTrendingDown className="text-rose-700" /><div><p className="text-[10px] font-bold uppercase tracking-wide text-slate-400">Costs</p><h2 className="text-sm font-black text-slate-950">Latest expenses</h2></div></div><Link to="/expenses" className="text-xs font-black text-violet-700">View all</Link></div>
              <div>{latestExpenses.length ? latestExpenses.map((expense) => <div key={expense.id} className="grid grid-cols-[minmax(0,1fr)_auto] gap-3 border-b border-slate-100 px-4 py-3 last:border-b-0"><div className="min-w-0"><p className="truncate text-sm font-black capitalize text-slate-950">{expense.category}</p><p className="mt-1 text-xs font-semibold text-slate-500">{dateLabel(expense.expenseDate)} - {expense.expenseType || "Expense"}</p></div><p className="num-tabular text-right text-sm font-black text-rose-700">{inr(expense.amount)}</p></div>) : <div className="p-5"><EmptyState title="No expenses recorded" description="Recorded expenses will appear here as finance activity is added." /></div>}</div>
            </section>
          </div>
          </div>
        </>
      )}
    </div>
  );
}
