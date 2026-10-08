import React, { useEffect, useMemo, useState } from "react";
import { FiAlertCircle, FiBarChart2, FiBriefcase, FiCreditCard, FiDownload, FiFileText, FiPieChart, FiTrendingDown, FiTrendingUp, FiUsers } from "react-icons/fi";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import PageHeader from "../../../components/ui/PageHeader";
import ChartCard from "../../../components/ui/ChartCard";
import LoadingState from "../../../components/ui/LoadingState";
import EmptyState from "../../../components/ui/EmptyState";
import ActionButton from "../../../components/ui/ActionButton";
import StatusBadge from "../../../components/ui/StatusBadge";
import AIReportGenerator from "../components/AIReportGenerator";
import { getStudents } from "../../students/services/studentService";
import { getClients } from "../../clients/services/clientService";
import { getInvoices } from "../../invoices/services/invoiceService";
import { getExpenses } from "../../expenses/services/expenseService";
import { getCompanyProfile } from "../../settings/services/settingsService";
import { exportFinanceManagementReportPDF, exportManagementWorkbook, exportToCSV } from "../../../utils/exportUtils";
import { useAuth } from "../../../context/AuthContext";

const months = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];
const shortMonths = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const inr = (value) => `Rs. ${Number(value || 0).toLocaleString("en-IN")}`;
const pct = (value) => `${Number(value || 0).toFixed(1)}%`;
const dateLabel = (value) => (value ? new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }) : "Not set");
const statusColors = { Paid: "#10b981", Partial: "#0ea5e9", Pending: "#f59e0b", Unpaid: "#8b5cf6", Overdue: "#ef4444", Cancelled: "#64748b" };
const invoiceValue = (invoice) => Number(invoice.amount || invoice.totalAmount || invoice.invoiceAmount || 0);
const expenseValue = (expense) => Number(expense.amount || expense.totalAmount || expense.total || 0);
const getValidDate = (...values) => {
  const value = values.find(Boolean);
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
};
const isoDate = (value) => {
  const date = value ? new Date(value) : null;
  if (!date || Number.isNaN(date.getTime())) return "";
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
};
const addAmount = (acc, key, amount) => {
  acc[key] = (acc[key] || 0) + amount;
  return acc;
};
const isStudentInvoice = (invoice) => {
  const type = String(invoice.recipientType || invoice.customerType || invoice.invoiceType || "").toLowerCase();
  return Boolean(invoice.studentId || invoice.studentName || type.includes("student") || type.includes("consumer"));
};
const invoiceDisplayName = (invoice) => (
  invoice.clientName
  || invoice.customerName
  || invoice.studentName
  || invoice.student?.name
  || invoice.client?.name
  || invoice.billToName
  || "Unassigned record"
);
const statusText = (invoice) => String(invoice.paymentStatus || "Unpaid").toLowerCase();

function ReportCard({ title, value, helper, meta, icon: Icon, card, accent, iconTone }) {
  return (
    <div className={`relative min-h-[148px] overflow-hidden rounded-2xl border p-4 text-left shadow-[0_12px_30px_rgba(15,23,42,0.08)] ${card}`}>
      <span className={`absolute inset-x-0 top-0 h-1 ${accent}`} aria-hidden="true" />
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <span className="inline-flex rounded-full bg-white/80 px-2.5 py-1 text-[10px] font-black uppercase tracking-wide text-slate-500 shadow-sm">{meta}</span>
          <p className="mt-3 text-sm font-black text-slate-600">{title}</p>
          <p className="num-tabular mt-1 break-words text-[24px] font-black leading-tight text-slate-950">{value}</p>
        </div>
        <span className={`grid h-12 w-12 shrink-0 place-items-center rounded-2xl shadow-lg ${iconTone}`}><Icon size={20} aria-hidden="true" /></span>
      </div>
      <p className="mt-4 truncate text-xs font-bold text-slate-500">{helper}</p>
    </div>
  );
}

function InsightPanel({ title, value, helper, tone }) {
  return (
    <div className={`rounded-2xl border p-4 ${tone}`}>
      <p className="text-xs font-black uppercase tracking-wide text-slate-500">{title}</p>
      <p className="num-tabular mt-2 text-xl font-black text-slate-950">{value}</p>
      <p className="mt-2 text-sm font-semibold leading-5 text-slate-600">{helper}</p>
    </div>
  );
}

function ProgressRow({ label, value, amount, count, tone = "bg-violet-600" }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-3">
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-black text-slate-900">{label}</p>
          {typeof count === "number" && <p className="mt-0.5 text-xs font-semibold text-slate-500">{count} record{count === 1 ? "" : "s"}</p>}
        </div>
        <p className="num-tabular shrink-0 text-sm font-black text-slate-950">{amount}</p>
      </div>
      <div className="mt-3 h-2 overflow-hidden rounded-full bg-slate-100">
        <span className={`block h-full rounded-full ${tone}`} style={{ width: `${Math.min(100, Math.max(0, value))}%` }} />
      </div>
      <p className="mt-1 text-right text-[11px] font-black text-slate-500">{pct(value)}</p>
    </div>
  );
}

export default function Reports() {
  const { user } = useAuth();
  const studentsModuleEnabled = user?.studentsModuleEnabled === true;
  const now = new Date();
  const [selectedMonth, setSelectedMonth] = useState(months[now.getMonth()]);
  const [selectedYear, setSelectedYear] = useState(String(now.getFullYear()));
  const [records, setRecords] = useState({ students: [], clients: [], invoices: [], expenses: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [exportingPdf, setExportingPdf] = useState(false);
  const [exportMessage, setExportMessage] = useState("");

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true);

      const datasets = await Promise.allSettled([
        studentsModuleEnabled ? getStudents() : Promise.resolve([]),
        getClients(),
        getInvoices(),
        getExpenses(),
      ]);
      const [students, clients, invoices, expenses] = datasets.map((result) => (
        result.status === "fulfilled" && Array.isArray(result.value) ? result.value : []
      ));
      const failedSections = datasets.filter((result) => result.status === "rejected").length;

      setRecords({ students, clients, invoices, expenses });
      setError(failedSections ? `${failedSections} report section${failedSections > 1 ? "s" : ""} could not load. Showing available data.` : "");
      setLoading(false);
    };
    fetchData();
  }, [studentsModuleEnabled]);

  const report = useMemo(() => {
    const selectedMonthIndex = months.indexOf(selectedMonth);
    const selectedYearNumber = Number(selectedYear);
    const invoiceWithDates = records.invoices.map((invoice) => ({ ...invoice, reportDate: getValidDate(invoice.issueDate, invoice.invoiceDate, invoice.createdAt) }));
    const expenseWithDates = records.expenses.map((expense) => ({ ...expense, reportDate: getValidDate(expense.expenseDate, expense.billDate, expense.createdAt) }));
    const periodInvoices = invoiceWithDates.filter((invoice) => invoice.reportDate?.getFullYear() === selectedYearNumber && invoice.reportDate.getMonth() === selectedMonthIndex);
    const periodExpenses = expenseWithDates.filter((expense) => expense.reportDate?.getFullYear() === selectedYearNumber && expense.reportDate.getMonth() === selectedMonthIndex);
    const previousMonthIndex = selectedMonthIndex === 0 ? 11 : selectedMonthIndex - 1;
    const previousYearNumber = selectedMonthIndex === 0 ? selectedYearNumber - 1 : selectedYearNumber;
    const previousInvoices = invoiceWithDates.filter((invoice) => invoice.reportDate?.getFullYear() === previousYearNumber && invoice.reportDate.getMonth() === previousMonthIndex);
    const previousExpenses = expenseWithDates.filter((expense) => expense.reportDate?.getFullYear() === previousYearNumber && expense.reportDate.getMonth() === previousMonthIndex);
    const yearInvoices = invoiceWithDates.filter((invoice) => invoice.reportDate?.getFullYear() === selectedYearNumber);
    const yearExpenses = expenseWithDates.filter((expense) => expense.reportDate?.getFullYear() === selectedYearNumber);

    const chartMap = shortMonths.reduce((acc, month) => {
      acc[month] = { month, revenue: 0, expenses: 0, profit: 0 };
      return acc;
    }, {});

    yearInvoices.forEach((invoice) => {
      const key = shortMonths[invoice.reportDate.getMonth()];
      const amount = invoiceValue(invoice);
      chartMap[key].revenue += amount;
      chartMap[key].profit += amount;
    });

    yearExpenses.forEach((expense) => {
      const key = shortMonths[expense.reportDate.getMonth()];
      const amount = expenseValue(expense);
      chartMap[key].expenses += amount;
      chartMap[key].profit -= amount;
    });

    const revenue = periodInvoices.reduce((sum, invoice) => sum + invoiceValue(invoice), 0);
    const expenses = periodExpenses.reduce((sum, expense) => sum + expenseValue(expense), 0);
    const previousRevenue = previousInvoices.reduce((sum, invoice) => sum + invoiceValue(invoice), 0);
    const previousExpensesTotal = previousExpenses.reduce((sum, expense) => sum + expenseValue(expense), 0);
    const paidInvoices = periodInvoices.filter((invoice) => statusText(invoice) === "paid");
    const unpaidInvoices = periodInvoices.filter((invoice) => statusText(invoice) !== "paid");
    const collected = paidInvoices.reduce((sum, invoice) => sum + invoiceValue(invoice), 0);
    const outstanding = Math.max(0, revenue - collected);
    const collectionRate = revenue > 0 ? (collected / revenue) * 100 : 0;
    const invoiceStatusMap = periodInvoices.reduce((acc, invoice) => {
      const key = invoice.paymentStatus || "Unpaid";
      acc[key] = (acc[key] || 0) + 1;
      return acc;
    }, {});

    const isEnabledStudentInvoice = (invoice) => studentsModuleEnabled && isStudentInvoice(invoice);
    const clientRevenue = periodInvoices.filter((invoice) => !isEnabledStudentInvoice(invoice)).reduce((acc, invoice) => (
      addAmount(acc, invoiceDisplayName(invoice), invoiceValue(invoice))
    ), {});
    const studentRevenue = periodInvoices.filter(isEnabledStudentInvoice).reduce((acc, invoice) => (
      addAmount(acc, invoiceDisplayName(invoice), invoiceValue(invoice))
    ), {});
    const expenseCategories = periodExpenses.reduce((acc, expense) => {
      const key = expense.category || "Uncategorized";
      return addAmount(acc, key, expenseValue(expense));
    }, {});
    const expenseCategoryCounts = periodExpenses.reduce((acc, expense) => {
      const key = expense.category || "Uncategorized";
      acc[key] = (acc[key] || 0) + 1;
      return acc;
    }, {});
    const directExpenses = periodExpenses.filter((expense) => expense.expenseType === "Direct").reduce((sum, expense) => sum + expenseValue(expense), 0);
    const indirectExpenses = Math.max(0, expenses - directExpenses);
    const clientInvoiceRevenue = Object.values(clientRevenue).reduce((sum, amount) => sum + amount, 0);
    const studentInvoiceRevenue = Object.values(studentRevenue).reduce((sum, amount) => sum + amount, 0);
    const sourceStats = periodInvoices.reduce((acc, invoice) => {
      const key = isEnabledStudentInvoice(invoice) ? "Student invoices" : "Client invoices";
      const amount = invoiceValue(invoice);
      const paid = statusText(invoice) === "paid";
      if (!acc[key]) acc[key] = { name: key, amount: 0, collected: 0, outstanding: 0, count: 0 };
      acc[key].amount += amount;
      acc[key].collected += paid ? amount : 0;
      acc[key].outstanding += paid ? 0 : amount;
      acc[key].count += 1;
      return acc;
    }, {});
    const chartData = Object.values(chartMap).filter((row, index) => (
      index === selectedMonthIndex || row.revenue > 0 || row.expenses > 0 || row.profit !== 0
    ));
    const expenseCategoryRows = Object.entries(expenseCategories)
      .map(([name, amount]) => ({ name, amount, count: expenseCategoryCounts[name] || 0, share: expenses > 0 ? (amount / expenses) * 100 : 0 }))
      .sort((a, b) => b.amount - a.amount)
      .slice(0, 6);
    const largestExpense = expenseCategoryRows[0];
    const invoiceSourceRows = Object.values(sourceStats)
      .map((item) => ({ ...item, share: revenue > 0 ? (item.amount / revenue) * 100 : 0, collectionRate: item.amount > 0 ? (item.collected / item.amount) * 100 : 0 }))
      .sort((a, b) => b.amount - a.amount);
    const bestSource = invoiceSourceRows.reduce((best, item) => (!best || item.collectionRate > best.collectionRate ? item : best), null);
    const profit = revenue - expenses;
    const previousProfit = previousRevenue - previousExpensesTotal;
    const change = (current, previous) => {
      if (previous === 0) return current === 0 ? 0 : 100;
      return ((current - previous) / Math.abs(previous)) * 100;
    };
    const dueToday = new Date();
    dueToday.setHours(0, 0, 0, 0);
    const receivableWatch = unpaidInvoices
      .map((invoice) => {
        const dueDate = getValidDate(invoice.dueDate, invoice.paymentDueDate);
        const dueTime = dueDate ? new Date(dueDate).setHours(0, 0, 0, 0) : null;
        const days = dueTime === null ? null : Math.round((dueTime - dueToday.getTime()) / 86400000);
        return {
          id: invoice.id,
          invoiceNumber: invoice.invoiceNumber || invoice.number || `Invoice ${invoice.id || ""}`.trim(),
          name: invoiceDisplayName(invoice),
          status: invoice.paymentStatus || "Unpaid",
          dueDate,
          days,
          amount: invoiceValue(invoice),
        };
      })
      .sort((a, b) => (a.days ?? 9999) - (b.days ?? 9999))
      .slice(0, 5);
    const expenseWatch = periodExpenses
      .map((expense) => ({
        id: expense.id,
        date: expense.reportDate,
        category: expense.category || "Uncategorized",
        type: expense.expenseType || "Expense",
        vendor: expense.vendorName || expense.vendor || expense.description || "Expense record",
        amount: expenseValue(expense),
      }))
      .sort((a, b) => b.amount - a.amount)
      .slice(0, 5);
    const evidenceRows = [
      ...periodInvoices.map((invoice) => ({
        id: `invoice-${invoice.id || invoice.invoiceNumber}`,
        date: invoice.reportDate,
        type: "Invoice",
        party: invoiceDisplayName(invoice),
        detail: invoice.invoiceNumber || invoice.number || invoice.paymentStatus || "Invoice",
        amount: invoiceValue(invoice),
        tone: "text-emerald-700",
      })),
      ...periodExpenses.map((expense) => ({
        id: `expense-${expense.id || expense.category}`,
        date: expense.reportDate,
        type: "Expense",
        party: expense.vendorName || expense.vendor || expense.category || "Expense",
        detail: expense.expenseType || expense.description || "Recorded expense",
        amount: -expenseValue(expense),
        tone: "text-rose-700",
      })),
    ].sort((a, b) => (b.date?.getTime() || 0) - (a.date?.getTime() || 0)).slice(0, 8);
    const managementVerdict = revenue === 0 && expenses === 0
      ? "No saved finance activity exists for this period."
      : outstanding > 0
        ? `${inr(outstanding)} is still blocked in unpaid or partial invoices.`
        : profit >= 0
          ? "The selected period is profitable with no unpaid invoice exposure."
          : "The selected period is loss-making because expenses are higher than saved invoice value.";

    return {
      revenue,
      expenses,
      profit,
      previousRevenue,
      previousExpenses: previousExpensesTotal,
      previousProfit,
      revenueChange: change(revenue, previousRevenue),
      expenseChange: change(expenses, previousExpensesTotal),
      profitChange: change(profit, previousProfit),
      collected,
      outstanding,
      collectionRate,
      receivableWatch,
      expenseWatch,
      evidenceRows,
      managementVerdict,
      periodInvoices,
      periodExpenses,
      selectedMonthInvoices: periodInvoices.length,
      selectedMonthExpenses: periodExpenses.length,
      directExpenses,
      indirectExpenses,
      chartData,
      topClients: Object.entries(clientRevenue)
        .map(([name, amount]) => ({ name, amount }))
        .sort((a, b) => b.amount - a.amount)
        .slice(0, 5),
      expenseCategories: expenseCategoryRows,
      largestExpense,
      averageExpense: periodExpenses.length ? expenses / periodExpenses.length : 0,
      invoiceSourceRows,
      bestSource,
      collectionData: [
        { name: "Collected", value: collected, color: "#10b981" },
        { name: "Outstanding", value: outstanding, color: "#ef4444" },
      ],
      sourceMix: [
        { name: "Client invoices", value: clientInvoiceRevenue, color: "#6d4aff" },
        ...(studentsModuleEnabled ? [{ name: "Student invoices", value: studentInvoiceRevenue, color: "#10b981" }] : []),
      ].filter((item) => item.value > 0),
      expenseTypeMix: [
        { name: "Direct", value: directExpenses, color: "#f59e0b" },
        { name: "Indirect", value: indirectExpenses, color: "#0ea5e9" },
      ],
      topStudents: Object.entries(studentRevenue)
        .map(([name, amount]) => ({ name, amount }))
        .sort((a, b) => b.amount - a.amount)
        .slice(0, 5),
      invoiceStatus: Object.entries(invoiceStatusMap).map(([name, value]) => ({ name, value, color: statusColors[name] || "#8b5cf6" })),
    };
  }, [records, selectedMonth, selectedYear, studentsModuleEnabled]);

  const years = [String(now.getFullYear()), String(now.getFullYear() - 1), String(now.getFullYear() - 2)];

  const handleExportPDF = async () => {
    if (exportingPdf) return;
    setExportingPdf(true);
    setExportMessage("");
    try {
      exportFinanceManagementReportPDF(report, `${selectedMonth} ${selectedYear}`, `Financial_Report_${selectedMonth}_${selectedYear}`);
      setExportMessage("PDF downloaded successfully.");
    } catch (exportError) {
      setExportMessage(exportError.message || "The PDF report could not be created.");
    } finally {
      setExportingPdf(false);
    }
  };

  const handleExportExcel = async () => {
    const companyProfile = await getCompanyProfile().catch(() => null);
    const organizationName = companyProfile?.companyName || companyProfile?.legalName || "DigiDARA Finance";
    const summary = [
      { Metric: "Revenue", Value: report.revenue },
      { Metric: "Collected", Value: report.collected },
      { Metric: "Outstanding", Value: report.outstanding },
      { Metric: "Expenses", Value: report.expenses },
      { Metric: "Net Profit/Loss", Value: report.profit },
      { Metric: "Collection Rate", Value: report.collectionRate / 100 },
      { Metric: "Invoices In Period", Value: report.selectedMonthInvoices },
      { Metric: "Expenses In Period", Value: report.selectedMonthExpenses },
    ];
    exportManagementWorkbook({
      metadata: {
        organizationName,
        reportPeriod: `${selectedMonth} ${selectedYear}`,
        generatedAt: new Date(),
        currency: "INR",
      },
      sheets: [
      { sheetName: "Executive Summary", title: "Financial Report Executive Summary", data: summary, summaryFormats: { Revenue: "currency", Collected: "currency", Outstanding: "currency", Expenses: "currency", "Net Profit/Loss": "currency", "Collection Rate": "percentage" } },
      { sheetName: "Year Movement", title: "Revenue, Expense and Profit Movement", data: report.chartData.map(({ month, revenue, expenses, profit }) => ({ Month: month, Revenue: revenue, Expenses: expenses, "Net Profit / Loss": profit })), currencyColumns: ["Revenue", "Expenses", "Net Profit / Loss"] },
      { sheetName: "Invoices", title: "Saved Invoices", data: report.periodInvoices.map((invoice) => ({
        Date: getValidDate(invoice.reportDate),
        Number: invoice.invoiceNumber || invoice.number || invoice.id,
        Recipient: invoiceDisplayName(invoice),
        Type: studentsModuleEnabled && isStudentInvoice(invoice) ? "Student" : "Client",
        Status: invoice.paymentStatus || "Unpaid",
        Amount: invoiceValue(invoice),
      })), currencyColumns: ["Amount"], dateColumns: ["Date"] },
      { sheetName: "Expenses", title: "Saved Expenses", data: report.periodExpenses.map((expense) => ({
        Date: getValidDate(expense.reportDate),
        Category: expense.category || "Uncategorized",
        Type: expense.expenseType || "Unassigned",
        Vendor: expense.vendorName || expense.vendor || expense.description || "Expense record",
        Amount: expenseValue(expense),
      })), currencyColumns: ["Amount"], dateColumns: ["Date"] },
      { sheetName: "Collection", title: "Collection Position", data: report.collectionData.map(({ name, value }) => ({ Category: name, Amount: value })), currencyColumns: ["Amount"] },
      { sheetName: "Spend Control", title: "Spend Control", data: report.expenseCategories.map((row) => ({
        Category: row.name,
        Amount: row.amount,
        Records: row.count,
        "Expense Share": row.share / 100,
      })), currencyColumns: ["Amount"], percentageColumns: ["Expense Share"] },
      { sheetName: "Invoice Portfolio", title: "Invoice Portfolio", data: report.invoiceSourceRows.map((row) => ({
        Source: row.name,
        Amount: row.amount,
        Invoices: row.count,
        Collected: row.collected,
        Outstanding: row.outstanding,
        "Revenue Share": row.share / 100,
        "Collection Rate": row.collectionRate / 100,
      })), currencyColumns: ["Amount", "Collected", "Outstanding"], percentageColumns: ["Revenue Share", "Collection Rate"] },
      { sheetName: "Receivable Watchlist", title: "Receivable Watchlist", data: report.receivableWatch.map((row) => ({
        Invoice: row.invoiceNumber,
        Recipient: row.name,
        Status: row.status,
        "Due Date": getValidDate(row.dueDate),
        Urgency: row.days === null ? "Due date missing" : row.days < 0 ? `${Math.abs(row.days)} days overdue` : row.days === 0 ? "Due today" : `${row.days} days left`,
        Amount: row.amount,
      })), currencyColumns: ["Amount"], dateColumns: ["Due Date"] },
      { sheetName: "Expense Watchlist", title: "Expense Watchlist", data: report.expenseWatch.map((row) => ({
        Date: getValidDate(row.date),
        Vendor: row.vendor,
        Category: row.category,
        Type: row.type,
        Amount: row.amount,
      })), currencyColumns: ["Amount"], dateColumns: ["Date"] },
      { sheetName: "Evidence Ledger", title: "Evidence Ledger", data: report.evidenceRows.map((row) => ({
        Date: getValidDate(row.date),
        Type: row.type,
        Party: row.party,
        Detail: row.detail,
        Amount: row.amount,
      })), currencyColumns: ["Amount"], dateColumns: ["Date"] },
      { sheetName: "Top Clients", title: "Top Clients", data: report.topClients.map(({ name, amount }) => ({ Client: name, Amount: amount })), currencyColumns: ["Amount"] },
      ...(studentsModuleEnabled ? [{ sheetName: "Top Students", title: "Top Students", data: report.topStudents.map(({ name, amount }) => ({ Student: name, Amount: amount })), currencyColumns: ["Amount"] }] : []),
      { sheetName: "Invoice Status", title: "Invoice Status", data: report.invoiceStatus.map(({ name, value }) => ({ Status: name, Invoices: value })) },
      ],
      fileName: `Financial_Report_${selectedMonth}_${selectedYear}`,
    });
  };

  if (loading) return <LoadingState text="Compiling reports..." />;

  return (
    <div id="reports-container" className="space-y-6">
      {error && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm font-semibold text-amber-800">
          {error}
        </div>
      )}
      {exportMessage && <div className="rounded-2xl border border-violet-200 bg-violet-50 px-4 py-3 text-sm font-semibold text-violet-800" role="status">{exportMessage}</div>}

      <PageHeader
        tone="purple"
        eyebrow="Reports"
        title="Finance Management Report"
        description={`A practical reading of saved invoices and expenses for ${selectedMonth} ${selectedYear}. No predicted values are included.`}
        actions={
          <>
            <div className="flex rounded-xl border border-[var(--border)] bg-[var(--purple-50)] p-1">
              <select value={selectedMonth} onChange={(event) => setSelectedMonth(event.target.value)} className="bg-transparent px-3 py-2 text-sm font-semibold text-slate-700 outline-none">
                {months.map((month) => <option key={month} value={month}>{month}</option>)}
              </select>
              <select value={selectedYear} onChange={(event) => setSelectedYear(event.target.value)} className="bg-transparent px-3 py-2 text-sm font-semibold text-slate-700 outline-none">
                {years.map((year) => <option key={year} value={year}>{year}</option>)}
              </select>
            </div>
            <ActionButton variant="secondary" icon={FiDownload} onClick={handleExportPDF} disabled={exportingPdf}>{exportingPdf ? "Preparing PDF…" : "PDF"}</ActionButton>
            <ActionButton variant="secondary" icon={FiDownload} onClick={handleExportExcel}>Excel</ActionButton>
            <ActionButton icon={FiDownload} onClick={() => exportToCSV([
              { section: "Summary", metric: "Revenue", value: report.revenue },
              { section: "Summary", metric: "Collected", value: report.collected },
              { section: "Summary", metric: "Outstanding", value: report.outstanding },
              { section: "Summary", metric: "Expenses", value: report.expenses },
              { section: "Summary", metric: "Net Profit/Loss", value: report.profit },
              { section: "Summary", metric: "Collection Rate", value: pct(report.collectionRate) },
              { section: "Summary", metric: "Invoices In Period", value: report.selectedMonthInvoices },
              { section: "Summary", metric: "Expenses In Period", value: report.selectedMonthExpenses },
              ...report.chartData.map((row) => ({ section: "Existing Year Movement", metric: row.month, revenue: row.revenue, expenses: row.expenses, profit: row.profit })),
              ...report.expenseCategories.map((row) => ({ section: "Spend Control", metric: row.name, value: row.amount, records: row.count, share: pct(row.share) })),
              ...report.invoiceSourceRows.map((row) => ({ section: "Invoice Portfolio", metric: row.name, value: row.amount, invoices: row.count, collected: row.collected, outstanding: row.outstanding, collectionRate: pct(row.collectionRate) })),
              ...report.receivableWatch.map((row) => ({ section: "Receivable Watchlist", metric: row.invoiceNumber, recipient: row.name, status: row.status, dueDate: dateLabel(row.dueDate), value: row.amount })),
              ...report.expenseWatch.map((row) => ({ section: "Expense Watchlist", metric: row.vendor, category: row.category, type: row.type, date: dateLabel(row.date), value: row.amount })),
              ...report.evidenceRows.map((row) => ({ section: "Evidence Ledger", metric: row.type, party: row.party, detail: row.detail, date: dateLabel(row.date), value: row.amount })),
              ...report.topClients.map((row) => ({ section: "Top Client", metric: row.name, value: row.amount })),
              ...(studentsModuleEnabled ? report.topStudents.map((row) => ({ section: "Top Student", metric: row.name, value: row.amount })) : []),
            ], `Analytics_${selectedMonth}_${selectedYear}`)}>CSV</ActionButton>
          </>
        }
      />

      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        <ReportCard title="Revenue" value={inr(report.revenue)} helper={`${report.selectedMonthInvoices} saved invoices in period`} meta="Billed" icon={FiTrendingUp} card="border-violet-200 bg-[linear-gradient(135deg,#F5F3FF_0%,#FFFFFF_58%,#EDE9FE_100%)]" accent="bg-violet-500" iconTone="bg-violet-600 text-white shadow-violet-200" />
        <ReportCard title="Expenses" value={inr(report.expenses)} helper={`${report.selectedMonthExpenses} saved expenses in period`} meta="Costs" icon={FiTrendingDown} card="border-rose-200 bg-[linear-gradient(135deg,#FFF1F2_0%,#FFFFFF_58%,#FFE4E6_100%)]" accent="bg-rose-500" iconTone="bg-rose-600 text-white shadow-rose-200" />
        <ReportCard title={report.profit >= 0 ? "Net Profit" : "Net Loss"} value={inr(report.profit)} helper="Period invoices minus period expenses" meta="Margin" icon={FiBarChart2} card={report.profit >= 0 ? "border-emerald-200 bg-[linear-gradient(135deg,#ECFDF5_0%,#FFFFFF_58%,#D1FAE5_100%)]" : "border-amber-200 bg-[linear-gradient(135deg,#FFFBEB_0%,#FFFFFF_58%,#FEF3C7_100%)]"} accent={report.profit >= 0 ? "bg-emerald-500" : "bg-amber-500"} iconTone={report.profit >= 0 ? "bg-emerald-600 text-white shadow-emerald-200" : "bg-amber-500 text-white shadow-amber-200"} />
        <ReportCard title="Collection Rate" value={pct(report.collectionRate)} helper={`${inr(report.outstanding)} unpaid or partial`} meta="Cash" icon={FiCreditCard} card="border-sky-200 bg-[linear-gradient(135deg,#EFF8FF_0%,#FFFFFF_58%,#DBEAFE_100%)]" accent="bg-sky-500" iconTone="bg-sky-600 text-white shadow-sky-200" />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <InsightPanel
          title="Cash Attention"
          value={report.selectedMonthInvoices > 0 ? (report.outstanding > 0 ? inr(report.outstanding) : "Clear") : "N/A"}
          helper={report.selectedMonthInvoices > 0 ? (report.outstanding > 0 ? "Unpaid or partial invoices need follow-up in this period." : "All selected-period invoice value is collected.") : "No invoices for the selected period."}
          tone="border-sky-200 bg-sky-50/80"
        />
        <InsightPanel
          title="Main Spend Pressure"
          value={report.largestExpense ? report.largestExpense.name : "No expense"}
          helper={report.largestExpense ? `${pct(report.largestExpense.share)} of period expenses, worth ${inr(report.largestExpense.amount)}.` : "No expense records exist for this period."}
          tone="border-rose-200 bg-rose-50/80"
        />
        <InsightPanel
          title="Strongest Collection Source"
          value={report.bestSource ? report.bestSource.name : "No invoices"}
          helper={report.bestSource ? `${pct(report.bestSource.collectionRate)} collected from ${report.bestSource.count} invoice${report.bestSource.count === 1 ? "" : "s"}.` : studentsModuleEnabled ? "Create invoices to compare client and student collections." : "Create client invoices to compare collection strength."}
          tone="border-emerald-200 bg-emerald-50/80"
        />
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[1.5fr_1fr]">
        <ChartCard title="Year Movement From Saved Records" description={`Invoice, expense, and profit movement available in ${selectedYear}.`}>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={report.chartData}>
                <defs>
                  <linearGradient id="reportRevenue" x1="0" x2="0" y1="0" y2="1">
                    <stop offset="5%" stopColor="#10B981" stopOpacity={0.25} />
                    <stop offset="95%" stopColor="#10B981" stopOpacity={0.02} />
                  </linearGradient>
                  <linearGradient id="reportExpenses" x1="0" x2="0" y1="0" y2="1">
                    <stop offset="5%" stopColor="#ef4444" stopOpacity={0.18} />
                    <stop offset="95%" stopColor="#ef4444" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" stroke="#64748b" fontSize={12} />
                <YAxis stroke="#64748b" fontSize={12} />
                <Tooltip formatter={(value) => inr(value)} />
                <Area type="monotone" dataKey="revenue" stroke="#10B981" fill="url(#reportRevenue)" strokeWidth={3} />
                <Area type="monotone" dataKey="expenses" stroke="#ef4444" fill="url(#reportExpenses)" strokeWidth={3} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>

        <ChartCard title="Profit Explanation" description="Shows which months improved or declined after saved expenses.">
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={report.chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="month" stroke="#64748b" fontSize={12} />
                <YAxis stroke="#64748b" fontSize={12} />
                <Tooltip formatter={(value) => inr(value)} />
                <Bar dataKey="profit" fill="#0f172a" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </ChartCard>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <ChartCard title="Receivable Watchlist" description="Unpaid or partial invoices in this period, sorted by due urgency.">
          <div className="space-y-3">
            {report.receivableWatch.length ? report.receivableWatch.map((invoice) => (
              <div key={invoice.id || invoice.invoiceNumber} className="grid gap-3 rounded-2xl border border-slate-200 bg-slate-50 p-4 sm:grid-cols-[1fr_auto] sm:items-center">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="truncate text-sm font-black text-slate-950">{invoice.invoiceNumber}</p>
                    <StatusBadge status={invoice.status} />
                  </div>
                  <p className="mt-1 text-sm font-semibold text-slate-600">{invoice.name}</p>
                  <p className="mt-1 text-xs font-bold text-slate-500">
                    Due {dateLabel(invoice.dueDate)} · {invoice.days === null ? "due date missing" : invoice.days < 0 ? `${Math.abs(invoice.days)} days overdue` : invoice.days === 0 ? "due today" : `${invoice.days} days left`}
                  </p>
                </div>
                <p className="num-tabular text-right text-lg font-black text-rose-700">{inr(invoice.amount)}</p>
              </div>
            )) : <EmptyState title="No receivable risk" description="No unpaid or partial invoices exist in this selected period." icon={FiCreditCard} />}
          </div>
        </ChartCard>

        <ChartCard title="Expense Investigation" description="Largest saved expenses and the categories causing pressure.">
          <div className="grid gap-4 lg:grid-cols-[0.9fr_1.1fr]">
            <div className="space-y-3">
              {report.expenseCategories.length ? report.expenseCategories.map((category, index) => (
                <ProgressRow
                  key={category.name}
                  label={`${index + 1}. ${category.name}`}
                  value={category.share}
                  amount={inr(category.amount)}
                  count={category.count}
                  tone={index === 0 ? "bg-rose-600" : "bg-violet-600"}
                />
              )) : <EmptyState title="No expense pressure" description="Expense categories will appear after bills or expenses are recorded." icon={FiTrendingDown} />}
            </div>
            <div className="space-y-2">
              {report.expenseWatch.length ? report.expenseWatch.map((expense) => (
                <div key={expense.id || `${expense.category}-${expense.amount}`} className="rounded-xl border border-slate-200 bg-white p-3">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-black text-slate-950">{expense.vendor}</p>
                      <p className="mt-1 text-xs font-bold text-slate-500">{dateLabel(expense.date)} · {expense.category} · {expense.type}</p>
                    </div>
                    <p className="num-tabular shrink-0 text-sm font-black text-rose-700">{inr(expense.amount)}</p>
                  </div>
                </div>
              )) : null}
            </div>
          </div>
        </ChartCard>
      </div>

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-[0.85fr_1.15fr]">
        <ChartCard title="Invoice Portfolio" description={studentsModuleEnabled ? "Client and student invoices compared by billed value, collection, and exposure." : "Client invoices compared by billed value, collection, and exposure."}>
          <div className="space-y-3">
            {report.invoiceSourceRows.length ? report.invoiceSourceRows.map((source) => (
              <div key={source.name} className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-black text-slate-950">{source.name}</p>
                    <p className="mt-1 text-xs font-semibold text-slate-500">{source.count} invoice{source.count === 1 ? "" : "s"} · {pct(source.share)} of billed value</p>
                  </div>
                  <p className="num-tabular text-sm font-black text-slate-950">{inr(source.amount)}</p>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2">
                  <div className="rounded-xl bg-white p-3">
                    <p className="text-[11px] font-black uppercase text-emerald-700">Collected</p>
                    <p className="num-tabular mt-1 text-sm font-black text-slate-950">{inr(source.collected)}</p>
                  </div>
                  <div className="rounded-xl bg-white p-3">
                    <p className="text-[11px] font-black uppercase text-rose-700">Outstanding</p>
                    <p className="num-tabular mt-1 text-sm font-black text-slate-950">{inr(source.outstanding)}</p>
                  </div>
                </div>
                <ProgressRow label="Collection strength" value={source.collectionRate} amount={pct(source.collectionRate)} tone="bg-emerald-600" />
              </div>
            )) : <EmptyState title="No invoice portfolio" description={studentsModuleEnabled ? "Client and student invoice performance will appear after invoices are created." : "Client invoice performance will appear after invoices are created."} icon={FiPieChart} />}
          </div>
        </ChartCard>

        <ChartCard title="Report Evidence Ledger" description="Latest invoice and expense records used in this selected-period report.">
          <div className="overflow-hidden rounded-2xl border border-slate-200">
            <table className="w-full text-left text-sm">
              <thead className="bg-slate-50 text-xs font-black uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-3">Date</th>
                  <th className="px-3 py-3">Record</th>
                  <th className="px-3 py-3">Party</th>
                  <th className="px-3 py-3 text-right">Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.evidenceRows.length ? report.evidenceRows.map((row) => (
                  <tr key={row.id} className="bg-white">
                    <td className="whitespace-nowrap px-3 py-3 text-xs font-bold text-slate-500">{dateLabel(row.date)}</td>
                    <td className="px-3 py-3"><p className="font-black text-slate-950">{row.type}</p><p className="text-xs text-slate-500">{row.detail}</p></td>
                    <td className="px-3 py-3 font-semibold text-slate-700">{row.party}</td>
                    <td className={`num-tabular whitespace-nowrap px-3 py-3 text-right font-black ${row.tone}`}>{inr(row.amount)}</td>
                  </tr>
                )) : (
                  <tr><td colSpan={4} className="p-6"><EmptyState title="No evidence records" description="Invoices and expenses for the selected period will appear here." icon={FiAlertCircle} /></td></tr>
                )}
              </tbody>
            </table>
          </div>
        </ChartCard>
      </div>

      <AIReportGenerator />
    </div>
  );
}
