import { computeRegister, type RegisterInput } from "./salary-register-calc";

export interface PayslipLine { label: string; amount: number }

export interface PayslipDownloadData {
    employeeName: string;
    department?: string | null;
    month: string;
    paymentDate?: string | null;
    earnings: PayslipLine[];
    deductions: PayslipLine[];
    /** Employer contributions: shown for information, not deducted from pay. */
    employer?: PayslipLine[];
    daysWorked?: string;
    uan?: string;
    esiNo?: string;
    netSalary: number;
}

/** The payroll row (plus optional saved salary register) a payslip is built from. */
export interface PayslipSource {
    month: string;
    basic_salary: number;
    hra?: number;
    allowances?: number;
    allowance_type?: string | null;
    pf_deduction?: number;
    tds?: number;
    net_salary: number;
    payment_date?: string | null;
    register?: (RegisterInput & { uan?: string; esi_no?: string }) | null;
}

/** Single place that decides what a payslip shows, so admin and employee payslips always match. */
export const payslipFromRecord = (rec: PayslipSource, employeeName: string, department?: string | null): PayslipDownloadData => {
    const base = { employeeName, department, month: rec.month, paymentDate: rec.payment_date };
    if (rec.register) {
        const c = computeRegister(rec.register);
        return {
            ...base,
            daysWorked: `${rec.register.days_worked} of ${rec.register.days_in_month}`,
            uan: rec.register.uan || "", esiNo: rec.register.esi_no || "",
            earnings: [{ label: "Basic", amount: c.basic }, { label: "Dearness Allowance (DA)", amount: c.da }, { label: "House Rent Allowance (HRA)", amount: c.hra }],
            deductions: [
                { label: "Provident Fund (EPF) - Employee 12%", amount: c.epf_ee },
                ...(c.esi_ee > 0 ? [{ label: "ESI - Employee", amount: c.esi_ee }] : []),
                ...(c.total_ded - c.epf_ee - c.esi_ee > 0 ? [{ label: "Other deductions", amount: c.total_ded - c.epf_ee - c.esi_ee }] : []),
            ],
            employer: [
                { label: "EPF - Employer 13%", amount: c.epf_er },
                ...(c.esi_er > 0 ? [{ label: "ESI - Employer", amount: c.esi_er }] : []),
            ],
            netSalary: c.net,
        };
    }
    const hra = Number(rec.hra || 0), allow = Number(rec.allowances || 0), tds = Number(rec.tds || 0);
    return {
        ...base,
        earnings: [
            { label: "Basic Salary", amount: Number(rec.basic_salary || 0) },
            ...(hra > 0 ? [{ label: "House Rent Allowance (HRA)", amount: hra }] : []),
            ...(allow > 0 ? [{ label: rec.allowance_type ? `${rec.allowance_type} Allowance` : "Allowances", amount: allow }] : []),
        ],
        deductions: [
            { label: "Provident Fund (PF) - Employee", amount: Number(rec.pf_deduction || 0) },
            ...(tds > 0 ? [{ label: "Tax Deducted at Source (TDS)", amount: tds }] : []),
        ],
        employer: Number(rec.pf_deduction || 0) > 0
            ? [{ label: "PF - Employer share", amount: Math.round((Number(rec.basic_salary || 0) + hra) * 0.7 * 0.13) }]
            : [],
        netSalary: Number(rec.net_salary || 0),
    };
};

const escapeHtml = (value: unknown) => String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");

const formatPayPeriod = (month: string) => {
    const match = /^(\d{4})-(\d{2})$/.exec(month || "");
    if (!match) return month;

    const date = new Date(Number(match[1]), Number(match[2]) - 1, 1);
    return Number.isNaN(date.getTime())
        ? month
        : date.toLocaleString("en-IN", { month: "long", year: "numeric" });
};

const formatPaymentDate = (value?: string | null) => {
    if (!value) return "-";
    const dateOnly = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
    const date = dateOnly
        ? new Date(Number(dateOnly[1]), Number(dateOnly[2]) - 1, Number(dateOnly[3]))
        : new Date(value);

    return Number.isNaN(date.getTime())
        ? "-"
        : date.toLocaleDateString("en-IN", { day: "2-digit", month: "2-digit", year: "numeric" });
};

const toWords = (value: number): string => {
    const ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine",
        "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen",
        "Seventeen", "Eighteen", "Nineteen"];
    const tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"];

    const convert = (number: number): string => {
        if (number < 20) return ones[number];
        if (number < 100) return tens[Math.floor(number / 10)] + (number % 10 ? ` ${ones[number % 10]}` : "");
        if (number < 1000) return `${ones[Math.floor(number / 100)]} Hundred${number % 100 ? ` ${convert(number % 100)}` : ""}`;
        if (number < 100000) return `${convert(Math.floor(number / 1000))} Thousand${number % 1000 ? ` ${convert(number % 1000)}` : ""}`;
        if (number < 10000000) return `${convert(Math.floor(number / 100000))} Lakh${number % 100000 ? ` ${convert(number % 100000)}` : ""}`;
        return `${convert(Math.floor(number / 10000000))} Crore${number % 10000000 ? ` ${convert(number % 10000000)}` : ""}`;
    };

    return Math.floor(value) === 0 ? "Zero" : convert(Math.floor(value));
};

const safeFilename = (value: string) => value
    .trim()
    .replace(/[^a-z0-9]+/gi, "_")
    .replace(/^_+|_+$/g, "") || "Employee";

const buildPayslipHtml = (data: PayslipDownloadData) => {
    const payPeriod = formatPayPeriod(data.month);
    const payDate = formatPaymentDate(data.paymentDate);
    const sum = (lines: PayslipLine[]) => lines.reduce((t, l) => t + Number(l.amount || 0), 0);
    const gross = sum(data.earnings);
    const totalDed = sum(data.deductions);
    const filename = `Payslip_${safeFilename(data.employeeName)}_${safeFilename(data.month)}`;
    const money = (value: number) => Number(value || 0).toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    const rows = (lines: PayslipLine[]) => lines.map((l) => `<tr><td>${escapeHtml(l.label)}</td><td>₹${money(l.amount)}</td></tr>`).join("");
    const ids = [
      data.daysWorked ? `<tr><td>Days Worked</td><td>${escapeHtml(data.daysWorked)}</td></tr>` : "",
      data.uan ? `<tr><td>UAN (PF No.)</td><td>${escapeHtml(data.uan)}</td></tr>` : "",
      data.esiNo ? `<tr><td>ESI No.</td><td>${escapeHtml(data.esiNo)}</td></tr>` : "",
    ].join("");

    return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>${escapeHtml(filename)}</title>
  <style>
    * { box-sizing: border-box; }
    html { background: #eef2f7; }
    body { margin: 0; padding: 28px; color: #172033; background: #eef2f7; font: 13px/1.45 Arial, Helvetica, sans-serif; }
    .document { width: 100%; max-width: 780px; min-height: 1040px; margin: 0 auto; padding: 44px 48px 36px; background: #fff; border: 1px solid #dbe3ef; box-shadow: 0 18px 48px rgba(15, 23, 42, .12); }
    .header { padding-bottom: 22px; border-bottom: 1px solid #dbe3ef; }
    .brand { display: flex; align-items: flex-start; gap: 14px; }
    .brand-copy { min-width: 0; }
    .company-name { font-size: 23px; font-weight: 800; color: #172033; letter-spacing: -.35px; }
    .company-sub { max-width: 410px; margin-top: 5px; color: #667085; font-size: 11.5px; line-height: 1.55; }
    .logo-img { flex: 0 0 auto; width: auto; height: 54px; object-fit: contain; }
    .title { margin: 26px 0 22px; padding: 12px 16px; border-left: 4px solid #2456E5; background: #F4F6FA; color: #172033; font-size: 15px; font-weight: 700; }
    .section-label { margin-bottom: 11px; color: #2456E5; font-size: 10.5px; font-weight: 800; letter-spacing: 1.45px; text-transform: uppercase; }
    .summary-grid { display: grid; grid-template-columns: minmax(0, 1.25fr) minmax(210px, .75fr); gap: 28px; align-items: center; margin-bottom: 28px; }
    .summary-left table { width: 100%; border-collapse: collapse; }
    .summary-left td { padding: 5px 0; vertical-align: top; font-size: 12.5px; }
    .summary-left td:first-child { width: 140px; color: #667085; }
    .summary-left td:last-child { color: #172033; font-weight: 700; }
    .net-pay-box { padding: 18px 20px; text-align: right; background: #f8fafc; border: 1px solid #dbe3ef; border-radius: 8px; }
    .net-pay-label { margin-bottom: 5px; color: #667085; font-size: 10px; font-weight: 700; letter-spacing: 1px; text-transform: uppercase; }
    .net-pay-amount { color: #172033; font-size: 31px; font-weight: 800; letter-spacing: -.7px; white-space: nowrap; }
    .earnings-table { width: 100%; border-collapse: collapse; margin-bottom: 14px; border: 1px solid #dbe3ef; }
    .earnings-table thead { background: #F4F6FA; }
    .earnings-table th { padding: 10px 13px; color: #2456E5; border-bottom: 1px solid #ccd8ed; font-size: 10.5px; font-weight: 800; letter-spacing: 1px; text-align: left; text-transform: uppercase; }
    .earnings-table th:last-child, .earnings-table td:last-child { text-align: right; }
    .earnings-table td { padding: 10px 13px; color: #344054; border-bottom: 1px solid #e7ecf3; font-size: 12.5px; }
    .earnings-table td:last-child { font-weight: 700; }
    .earnings-table tr:last-child td { border-bottom: 0; }
    .earnings-table .total-row td { color: #172033; background: #f8fafc; border-top: 2px solid #dbe3ef; font-weight: 800; }
    .split { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; align-items: start; margin-bottom: 14px; }
    .split .earnings-table, .earnings-table.employer { margin-bottom: 0; }
    .earnings-table.employer { margin-bottom: 14px; }
    .earnings-table.employer th { color: #667085; }
    .net-row { width: 100%; margin-top: 12px; border-collapse: collapse; background: #edf3ff; border: 1px solid #ccd8ed; }
    .net-row td { padding: 13px 14px; color: #172033; font-size: 14px; font-weight: 800; }
    .net-row td:last-child { color: #1C44C2; font-size: 16px; text-align: right; }
    .words-row { margin: 20px 0; padding: 14px 16px; color: #172033; border-top: 1px dashed #b8c2d1; border-bottom: 1px dashed #b8c2d1; font-size: 12.5px; font-weight: 700; text-align: center; }
    .footer { margin-top: 38px; padding-top: 16px; color: #7b8494; border-top: 1px solid #e7ecf3; font-size: 10.5px; font-style: italic; text-align: center; }
    @page { size: A4 portrait; margin: 0; }
    @media print {
      html, body { background: #fff; }
      body { padding: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
      .document { width: auto; max-width: none; min-height: 0; padding: 12mm; border: 0; box-shadow: none; }
      .header, .summary-grid, .split, .earnings-table, .net-row, .words-row, .footer { break-inside: avoid; page-break-inside: avoid; }
    }
  </style>
</head>
<body>
  <main class="document">
    <div class="header">
      <div class="brand">
        <img class="logo-img" src="${window.location.origin}/DD%20logo.jpg" alt="DigiDARA Technologies Logo" />
        <div class="brand-copy">
          <div class="company-name">DigiDARA Technologies</div>
          <div class="company-sub">2nd Floor, bus stand, Periyasamy Tower, No 8,<br/>near Chathiram, Tiruchirappalli, Tamil Nadu 620002</div>
        </div>
      </div>
    </div>

    <div class="title">Payslip for the month of ${escapeHtml(payPeriod)}</div>

    <div class="section-label">Employee Pay Summary</div>
    <div class="summary-grid">
      <div class="summary-left">
        <table>
          <tr><td>Employee Name</td><td>${escapeHtml(data.employeeName)}</td></tr>
          <tr><td>Designation</td><td>${escapeHtml(data.department || "Staff")}</td></tr>
          <tr><td>Pay Period</td><td>${escapeHtml(payPeriod)}</td></tr>
          <tr><td>Payment Date</td><td>${escapeHtml(payDate)}</td></tr>
          ${ids}
        </table>
      </div>
      <div class="net-pay-box">
        <div class="net-pay-label">Employee Net Pay</div>
        <div class="net-pay-amount">₹${money(data.netSalary)}</div>
      </div>
    </div>

    <div class="split">
      <table class="earnings-table">
        <thead><tr><th>Earnings</th><th>Amount</th></tr></thead>
        <tbody>
          ${rows(data.earnings)}
          <tr class="total-row"><td>Gross Earnings</td><td>₹${money(gross)}</td></tr>
        </tbody>
      </table>
      <table class="earnings-table">
        <thead><tr><th>Deductions</th><th>Amount</th></tr></thead>
        <tbody>
          ${rows(data.deductions)}
          <tr class="total-row"><td>Total Deductions</td><td>₹${money(totalDed)}</td></tr>
        </tbody>
      </table>
    </div>

    ${data.employer && data.employer.length ? `
    <table class="earnings-table employer">
      <thead><tr><th>Employer Contributions (not deducted from your pay)</th><th>Amount</th></tr></thead>
      <tbody>${rows(data.employer)}</tbody>
    </table>` : ""}

    <table class="net-row"><tr><td>NET PAY (Gross Earnings − Deductions)</td><td>₹${money(data.netSalary)}</td></tr></table>
    <div class="words-row">Total Net Payable ₹${money(data.netSalary)} &nbsp;(Indian Rupee ${toWords(data.netSalary)} Only)</div>
    <div class="footer">- This document has been automatically generated by DigiDARA Payroll; therefore, a signature is not required. -</div>
  </main>
</body>
</html>`;
};

const waitForDocumentAssets = async (doc: Document) => {
    const images = Array.from(doc.images);
    await Promise.all(images.map((img) => {
        if (img.complete) return Promise.resolve();
        return new Promise<void>((resolve) => {
            img.addEventListener("load", () => resolve(), { once: true });
            img.addEventListener("error", () => resolve(), { once: true });
        });
    }));

    if (doc.fonts?.ready) await doc.fonts.ready;
};

export const downloadPayslip = async (data: PayslipDownloadData): Promise<void> => {
    const iframe = document.createElement("iframe");
    iframe.setAttribute("title", `Payslip for ${data.employeeName}`);
    iframe.setAttribute("aria-hidden", "true");
    iframe.style.cssText = "position:fixed;right:0;bottom:0;width:1px;height:1px;border:0;opacity:0;pointer-events:none";
    document.body.appendChild(iframe);

    const frameWindow = iframe.contentWindow;
    const frameDocument = iframe.contentDocument;
    if (!frameWindow || !frameDocument) {
        iframe.remove();
        throw new Error("PDF preparation is not supported in this browser.");
    }

    let cleanupTimer: number | undefined;
    const cleanup = () => {
        if (cleanupTimer) window.clearTimeout(cleanupTimer);
        iframe.remove();
    };

    try {
        frameDocument.open();
        frameDocument.write(buildPayslipHtml(data));
        frameDocument.close();

        await waitForDocumentAssets(frameDocument);
        await new Promise<void>((resolve) => window.requestAnimationFrame(() => resolve()));

        frameWindow.onafterprint = cleanup;
        cleanupTimer = window.setTimeout(cleanup, 60000);
        frameWindow.focus();
        frameWindow.print();
    } catch (error) {
        cleanup();
        throw error;
    }
};
