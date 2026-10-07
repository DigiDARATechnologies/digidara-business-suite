import jsPDF from 'jspdf';
import autoTable from 'jspdf-autotable';
import * as XLSX from '@e965/xlsx';
import { saveAs } from 'file-saver';
import html2canvas from 'html2canvas';
import logoImg from '../assets/logos/DD logo.jpg';

// html2canvas does not support CSS Color 4 oklch() values. The application
// palette uses them in generated styles, so translate them to sRGB only while
// capturing a PDF.
const clampColor = (value) => Math.min(1, Math.max(0, value));
const linearToSrgb = (value) => {
  const linear = clampColor(value);
  return Math.round(255 * (linear <= 0.0031308 ? 12.92 * linear : 1.055 * (linear ** (1 / 2.4)) - 0.055));
};
const parsePdfColorNumber = (value, percentageScale = 1) => {
  const trimmed = String(value).trim();
  return trimmed.endsWith('%') ? (Number.parseFloat(trimmed) / 100) * percentageScale : Number.parseFloat(trimmed);
};
const oklabToSrgb = (lightness, a, b) => {
  const l = lightness + 0.3963377774 * a + 0.2158037573 * b;
  const m = lightness - 0.1055613458 * a - 0.0638541728 * b;
  const s = lightness - 0.0894841775 * a - 1.291485548 * b;
  const l3 = l ** 3;
  const m3 = m ** 3;
  const s3 = s ** 3;
  return `rgb(${linearToSrgb(4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3)}, ${linearToSrgb(-1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3)}, ${linearToSrgb(-0.0041960863 * l3 - 0.7034186147 * m3 + 1.707614701 * s3)})`;
};
const oklchToSrgb = (lightness, chroma, hue) => {
  const angle = (hue * Math.PI) / 180;
  return oklabToSrgb(lightness, chroma * Math.cos(angle), chroma * Math.sin(angle));
};
const fallbackPdfColor = 'rgb(100, 116, 139)';
const sanitizePdfColors = (value) => String(value || '')
  .replace(/oklch\(\s*([^\s]+)\s+([^\s]+)\s+([^\s]+)(?:\s*\/\s*[^)]+)?\s*\)/gi, (match, l, c, h) => {
    const lightness = parsePdfColorNumber(l, 1);
    const chroma = parsePdfColorNumber(c, 0.4);
    const hue = parsePdfColorNumber(h, 360);
    return [lightness, chroma, hue].every(Number.isFinite) ? oklchToSrgb(lightness, chroma, hue) : fallbackPdfColor;
  })
  .replace(/oklab\(\s*([^\s]+)\s+([^\s]+)\s+([^\s]+)(?:\s*\/\s*[^)]+)?\s*\)/gi, (match, l, a, b) => {
    const lightness = parsePdfColorNumber(l, 1);
    const aValue = parsePdfColorNumber(a, 0.4);
    const bValue = parsePdfColorNumber(b, 0.4);
    return [lightness, aValue, bValue].every(Number.isFinite) ? oklabToSrgb(lightness, aValue, bValue) : fallbackPdfColor;
  });
const sanitizePdfCapture = (clonedDocument) => {
  clonedDocument.querySelectorAll('style').forEach((style) => { style.textContent = sanitizePdfColors(style.textContent); });
  clonedDocument.querySelectorAll('link[rel="stylesheet"]').forEach((link) => {
    try {
      const cssText = [...(link.sheet?.cssRules || [])].map((rule) => rule.cssText).join('\n');
      if (!cssText) return;
      const style = clonedDocument.createElement('style');
      style.textContent = sanitizePdfColors(cssText);
      link.replaceWith(style);
    } catch {
      // Cross-origin stylesheets are not required for the report export.
    }
  });
  clonedDocument.querySelectorAll('[style]').forEach((element) => {
    element.setAttribute('style', sanitizePdfColors(element.getAttribute('style')));
  });
};
const temporarilySanitizePdfStyles = () => {
  const restores = [];
  document.querySelectorAll('style').forEach((style) => {
    const original = style.textContent;
    const sanitized = sanitizePdfColors(original);
    if (sanitized !== original) {
      style.textContent = sanitized;
      restores.push(() => { style.textContent = original; });
    }
  });
  return () => restores.reverse().forEach((restore) => restore());
};

export const SIGNATURE_IMAGE_PATH = '/assets/DD Signature.png';

export const COMPANY_PROFILE = {
  name: 'Finance Team',
  addressLines: [],
  address: '',
  gstin: '',
  phone: '',
  email: '',
  website: '',
  founder: '',
  founderTitle: '',
  legalName: 'Finance Team',
};

const toBase64 = (url, options = {}) =>
  new Promise((resolve) => {
    const img = new Image();
    img.setAttribute('crossOrigin', 'anonymous');
    img.onload = () => {
      const canvas = document.createElement('canvas');
      canvas.width = img.width;
      canvas.height = img.height;
      const ctx = canvas.getContext('2d');
      ctx.drawImage(img, 0, 0);

      if (options.removeDarkBackground) {
        const imageData = ctx.getImageData(0, 0, canvas.width, canvas.height);
        const pixels = imageData.data;

        for (let index = 0; index < pixels.length; index += 4) {
          const red = pixels[index];
          const green = pixels[index + 1];
          const blue = pixels[index + 2];
          const max = Math.max(red, green, blue);

          if (max < 36) {
            pixels[index + 3] = 0;
          }
        }

        ctx.putImageData(imageData, 0, 0);
      }

      resolve(canvas.toDataURL(options.format || 'image/png'));
    };
    img.onerror = () => resolve(null);
    img.src = url;
  });

export const getCleanSignatureDataUrl = () =>
  toBase64(SIGNATURE_IMAGE_PATH, { removeDarkBackground: true, format: 'image/png' });

const toNumber = (value) => {
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : 0;
};

const roundMoney = (value) => Math.round((toNumber(value) + Number.EPSILON) * 100) / 100;

export const formatInvoiceCurrency = (value, currency = 'INR') =>
  new Intl.NumberFormat('en-IN', { style: 'currency', currency, minimumFractionDigits: 2 }).format(roundMoney(value));

const formatPdfAmount = (value) =>
  roundMoney(value).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const formatInvoiceDate = (value) => {
  if (!value) return 'Not set';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return String(value);
  return date.toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' });
};

const smallNumbers = [
  '', 'One', 'Two', 'Three', 'Four', 'Five', 'Six', 'Seven', 'Eight', 'Nine', 'Ten',
  'Eleven', 'Twelve', 'Thirteen', 'Fourteen', 'Fifteen', 'Sixteen', 'Seventeen',
  'Eighteen', 'Nineteen',
];
const tensNumbers = ['', '', 'Twenty', 'Thirty', 'Forty', 'Fifty', 'Sixty', 'Seventy', 'Eighty', 'Ninety'];

const wordsBelowHundred = (num) => {
  if (num < 20) return smallNumbers[num];
  return `${tensNumbers[Math.floor(num / 10)]}${num % 10 ? ` ${smallNumbers[num % 10]}` : ''}`;
};

const wordsBelowThousand = (num) => {
  const hundred = Math.floor(num / 100);
  const rest = num % 100;
  return `${hundred ? `${smallNumbers[hundred]} Hundred` : ''}${hundred && rest ? ' ' : ''}${rest ? wordsBelowHundred(rest) : ''}`;
};

export const amountInIndianWords = (amount) => {
  let num = Math.round(toNumber(amount));
  if (num <= 0) return 'Indian Rupee Zero Only';

  const crore = Math.floor(num / 10000000);
  num %= 10000000;
  const lakh = Math.floor(num / 100000);
  num %= 100000;
  const thousand = Math.floor(num / 1000);
  num %= 1000;

  const parts = [];
  if (crore) parts.push(`${wordsBelowThousand(crore)} Crore`);
  if (lakh) parts.push(`${wordsBelowThousand(lakh)} Lakh`);
  if (thousand) parts.push(`${wordsBelowThousand(thousand)} Thousand`);
  if (num) parts.push(wordsBelowThousand(num));

  return `Indian Rupee ${parts.join(' ')} Only`;
};

const resolveItems = (invoice) => {
  if (Array.isArray(invoice.items) && invoice.items.length) {
    return invoice.items.map((item) => ({
      description: item.description || invoice.description || 'Item details unavailable',
      hsnSac: item.hsnSac || item.hsnSacCode || invoice.hsnSacCode || '9983',
      quantity: toNumber(item.qty || item.quantity || 1) || 1,
      rate: toNumber(item.unitPrice || item.rate || item.amount),
      discount: toNumber(item.discount ?? item.discountRate),
      lineSubtotal: toNumber(item.lineSubtotal),
      lineTotal: toNumber(item.lineTotal),
      taxAmount: toNumber(item.taxAmount),
      taxRate: toNumber(item.tax ?? item.taxRate),
    }));
  }

  return [{
    description: invoice.description || 'Item details unavailable (legacy invoice)',
    hsnSac: invoice.hsnSacCode || invoice.hsnSac || '9983',
    quantity: 1,
    rate: toNumber(invoice.amount),
    discount: 0,
  }];
};

export const getInvoiceFinancials = (invoice = {}) => {
  const explicitGrandTotal = toNumber(invoice.totalAmount || invoice.grandTotal || invoice.total || invoice.amount);
  const persistedTax = toNumber(invoice.taxAmount);
  const explicitCgst = toNumber(invoice.cgstAmount || invoice.cgst) || persistedTax / 2;
  const explicitSgst = toNumber(invoice.sgstAmount || invoice.sgst) || persistedTax / 2;
  const explicitSubtotal = toNumber(invoice.taxableAmount || invoice.subtotal || invoice.baseAmount);
  const adjustment = toNumber(invoice.adjustment || invoice.roundOff);
  const items = resolveItems(invoice);

  let subtotal = explicitSubtotal;
  let cgst = explicitCgst;
  let sgst = explicitSgst;
  let grandTotal = explicitGrandTotal;

  if (!grandTotal) {
    grandTotal = items.reduce((sum, item) => {
      const gross = item.quantity * item.rate;
      const discounted = gross - (gross * item.discount / 100);
      return sum + discounted;
    }, 0);
  }

  if (!subtotal) {
    subtotal = grandTotal / 1.18;
    cgst = subtotal * 0.09;
    sgst = subtotal * 0.09;
  }

  const normalizedItems = items.map((item, index) => {
    const gross = item.lineSubtotal || item.quantity * item.rate;
    const amount = gross - (gross * item.discount / 100);
    const itemCgst = item.taxAmount ? item.taxAmount / 2 : amount * item.taxRate / 200;
    const itemSgst = item.taxAmount ? item.taxAmount / 2 : amount * item.taxRate / 200;

    return {
      index: index + 1,
      description: item.description,
      hsnSac: item.hsnSac,
      rate: amount,
      cgstPercent: item.taxRate / 2,
      cgstAmount: itemCgst,
      sgstPercent: item.taxRate / 2,
      sgstAmount: itemSgst,
      amount,
    };
  });

  const paymentMade = invoice.paymentMade !== undefined
    ? toNumber(invoice.paymentMade)
    : invoice.paymentStatus === 'Paid'
      ? grandTotal
      : 0;
  const balanceDue = Math.max(0, grandTotal - paymentMade);

  return {
    items: normalizedItems,
    subtotal: roundMoney(subtotal),
    cgst: roundMoney(cgst),
    sgst: roundMoney(sgst),
    adjustment: roundMoney(adjustment),
    grandTotal: roundMoney(grandTotal),
    paymentMade: roundMoney(paymentMade),
    balanceDue: roundMoney(balanceDue),
    amountWords: invoice.currency === 'INR' || !invoice.currency
      ? amountInIndianWords(grandTotal)
      : `${invoice.currency} ${roundMoney(grandTotal).toFixed(2)} Only`,
  };
};

const drawTextLines = (doc, lines, x, y, options = {}) => {
  let currentY = y;
  lines.filter(Boolean).forEach((line) => {
    const wrapped = doc.splitTextToSize(String(line), options.maxWidth || 70);
    doc.text(wrapped, x, currentY, options.align ? { align: options.align } : undefined);
    currentY += wrapped.length * (options.lineHeight || 4.2);
  });
  return currentY;
};

export const exportInvoicePDF = async (invoice = {}, companyProfile = null) => {
  const profile = companyProfile || COMPANY_PROFILE;
  const doc = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
  const pageWidth = doc.internal.pageSize.getWidth();
  const financials = getInvoiceFinancials(invoice);
  const logoBase64 = await toBase64(logoImg, { format: 'image/jpeg' });
  const signatureBase64 = await getCleanSignatureDataUrl();
  const left = 14;
  const top = 18;
  const width = 182;
  const right = left + width;
  const bottom = 282;
  const lineColor = [82, 82, 82];

  const labelValue = (label, value, x, y) => {
    doc.setFont('helvetica', 'normal');
    doc.text(label, x, y);
    doc.setFont('helvetica', 'bold');
    doc.text(`: ${value}`, x + 43, y);
  };

  doc.setFont('helvetica', 'normal');
  doc.setTextColor(0, 0, 0);
  doc.setDrawColor(...lineColor);
  doc.setLineWidth(0.45);
  doc.rect(left, top, width, bottom - top);

  doc.rect(left, top, width, 40);
  const companyName = profile.companyName || profile.name || 'Finance Team';
  const isDigidara = companyName.toLowerCase().includes('digidara');
  if (logoBase64 && isDigidara) {
    doc.addImage(logoBase64, 'JPEG', left + 3, top + 1.5, 40, 37);
  } else {
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(20);
    doc.text(companyName.slice(0, 2).toUpperCase(), left + 14, top + 22, { align: 'center' });
  }

  doc.setFont('helvetica', 'bold');
  doc.setFontSize(9.5);
  doc.text(companyName, left + 47, top + 6);
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(6.8);
  const contacts = [];
  if (profile.gstin || profile.gst) contacts.push(`GSTIN: ${profile.gstin || profile.gst}`);
  if (profile.phone || profile.email) contacts.push(`Contact: ${[profile.phone, profile.email].filter(Boolean).join(' | ')}`);
  
  drawTextLines(doc, [
    profile.address,
    ...contacts,
    (profile.website || '').replace(/^https?:\/\//, '').replace(/\/$/, ''),
  ], left + 47, top + 12, { maxWidth: 91, lineHeight: 3.45 });

  doc.setFont('helvetica', 'bold');
  doc.setFontSize(16);
  doc.text('TAX INVOICE', right - 2, top + 36, { align: 'right' });

  const detailsY = top + 40;
  doc.rect(left, detailsY, width, 18);
  doc.setFontSize(7.2);
  labelValue('Invoice Number', invoice.invoiceNumber || 'Draft', left + 2, detailsY + 3.7);
  labelValue('Invoice Date', formatInvoiceDate(invoice.issueDate), left + 2, detailsY + 8);
  labelValue('Terms', invoice.terms || 'Due on Receipt', left + 2, detailsY + 12.3);
  labelValue('Due Date', formatInvoiceDate(invoice.dueDate), left + 2, detailsY + 16.6);

  const billY = detailsY + 18;
  doc.setFillColor(245, 245, 245);
  doc.rect(left, billY, width, 5, 'FD');
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(7.2);
  doc.text('Bill To', left + 2, billY + 3.4);
  const billToLines = [
    ['Name', invoice.clientName || invoice.studentName],
    ['Company', invoice.clientCompany || invoice.companyName],
    ['Email', invoice.clientEmail || invoice.email],
    ['Phone', invoice.clientPhone || invoice.phone],
    ['GSTIN', invoice.clientGST || invoice.gstin],
    ['Address', invoice.clientAddress || invoice.address],
  ].filter(([, value]) => Boolean(value)).map(([label, value]) => `${label}: ${value}`);
  if (!billToLines.length) billToLines.push('Billing information not recorded');
  const billToHeight = 24;
  doc.rect(left, billY + 5, width, billToHeight);
  doc.setFontSize(7.2);
  doc.setFont('helvetica', 'normal');
  drawTextLines(doc, billToLines, left + 2, billY + 8.8, { maxWidth: 176, lineHeight: 3.35 });

  const tableY = billY + 5 + billToHeight;
  autoTable(doc, {
    startY: tableY,
    theme: 'grid',
    margin: { left, right: pageWidth - right },
    tableWidth: width,
    styles: {
      font: 'helvetica',
      fontSize: 6.5,
      cellPadding: 1.35,
      lineColor,
      lineWidth: 0.16,
      overflow: 'linebreak',
      valign: 'top',
    },
    headStyles: { fillColor: [242, 242, 242], textColor: [0, 0, 0], fontStyle: 'bold', halign: 'center', valign: 'middle' },
    bodyStyles: { textColor: [0, 0, 0], minCellHeight: 10 },
    columnStyles: {
      0: { cellWidth: 9, halign: 'center' },
      1: { cellWidth: 38 },
      2: { cellWidth: 18, halign: 'center' },
      3: { cellWidth: 20, halign: 'right' },
      4: { cellWidth: 20, halign: 'center' },
      5: { cellWidth: 20, halign: 'right' },
      6: { cellWidth: 20, halign: 'center' },
      7: { cellWidth: 20, halign: 'right' },
      8: { cellWidth: 17, halign: 'right' },
    },
    head: [
      [
        { content: 'S.No', rowSpan: 2 },
        { content: 'Item & Description', rowSpan: 2 },
        { content: 'HSN/SAC', rowSpan: 2 },
        { content: 'Rate', rowSpan: 2 },
        { content: 'CGST', colSpan: 2 },
        { content: 'SGST', colSpan: 2 },
        { content: 'Amount', rowSpan: 2 },
      ],
      ['%', 'Amt', '%', 'Amt'],
    ],
    body: financials.items.map((item) => [
      item.index,
      item.description,
      item.hsnSac,
      formatPdfAmount(item.rate),
      `${item.cgstPercent}%`,
      formatPdfAmount(item.cgstAmount),
      `${item.sgstPercent}%`,
      formatPdfAmount(item.sgstAmount),
      formatPdfAmount(item.amount),
    ]),
  });

  let y = doc.lastAutoTable.finalY;
  if (y > 180) {
    doc.addPage();
    y = top;
    doc.rect(left, top, width, bottom - top);
  }

  const detailTop = y;
  const detailHeight = 98;
  const totalsX = left + 102;
  doc.rect(left, detailTop, width, detailHeight);
  doc.line(totalsX, detailTop, totalsX, detailTop + 90);

  doc.setFont('helvetica', 'bold');
  doc.setFontSize(7.2);
  doc.text('Amount in Words', left + 2, detailTop + 5);
  doc.setFont('helvetica', 'bolditalic');
  doc.text(doc.splitTextToSize(financials.amountWords, 92), left + 2, detailTop + 9);

  const totalRows = [
    ['Sub Total', financials.subtotal],
    ['CGST', financials.cgst],
    ['SGST', financials.sgst],
    ['Adjustment', financials.adjustment],
    ['Total', financials.grandTotal],
    ['Payment Made', financials.paymentMade],
    ['Balance Due', financials.balanceDue],
  ];

  let totalY = detailTop + 5;
  totalRows.forEach(([label, value]) => {
    const isBold = label === 'Total' || label === 'Balance Due';
    const isPayment = label === 'Payment Made' && value > 0;
    doc.setFont('helvetica', isBold ? 'bold' : 'normal');
    doc.setFontSize(7);
    doc.setTextColor(0, 0, 0);
    doc.text(label, right - 35, totalY, { align: 'right' });
    doc.setTextColor(isPayment ? 200 : 0, 0, 0);
    doc.text(formatPdfAmount(value), right - 2, totalY, { align: 'right' });
    totalY += 4.8;
  });
  doc.setTextColor(0, 0, 0);

  const signatureY = detailTop + 42;
  doc.line(totalsX, signatureY, right, signatureY);
  if (signatureBase64 && isDigidara) {
    doc.addImage(signatureBase64, 'PNG', totalsX + 18, signatureY + 8, 58, 21, undefined, 'FAST');
  } else {
    doc.setDrawColor(0, 0, 0);
    doc.line(totalsX + 18, signatureY + 24, totalsX + 86, signatureY + 24);
    doc.setDrawColor(...lineColor);
  }
  doc.setTextColor(0, 0, 0);
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(6);
  doc.text('Authorized Signature', totalsX + 51, signatureY + 32, { align: 'center' });
  doc.text(companyName, totalsX + 51, signatureY + 37, { align: 'center' });
  doc.setFont('helvetica', 'normal');
  doc.text('Authorized Signatory', totalsX + 51, signatureY + 40.5, { align: 'center' });

  const thankYouY = detailTop + 90;
  doc.line(left, thankYouY, right, thankYouY);
  doc.setFont('helvetica', 'bold');
  doc.setFontSize(8);
  doc.text('Thank you for your business.', left + width / 2, thankYouY + 3.5, { align: 'center' });
  doc.setFont('helvetica', 'normal');
  doc.setFontSize(6.5);
  doc.setTextColor(85, 85, 85);
  doc.text('We appreciate your trust and look forward to serving you again.', left + width / 2, thankYouY + 6.8, { align: 'center' });
  doc.setTextColor(0, 0, 0);

  doc.save(`Tax_Invoice_${invoice.invoiceNumber || 'Draft'}.pdf`);
};

export const exportToExcel = (data, fileName, sheetName = 'Invoices') => {
  const worksheet = XLSX.utils.json_to_sheet(data);
  const workbook = XLSX.utils.book_new();
  XLSX.utils.book_append_sheet(workbook, worksheet, sheetName);
  const buffer = XLSX.write(workbook, { bookType: 'xlsx', type: 'array' });
  saveAs(
    new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;charset=UTF-8' }),
    `${fileName}.xlsx`
  );
};

export const exportMultipleToExcel = (sheets, fileName) => {
  const workbook = XLSX.utils.book_new();
  sheets.forEach(({ sheetName, data }) => {
    XLSX.utils.book_append_sheet(workbook, XLSX.utils.json_to_sheet(data), sheetName);
  });
  const buffer = XLSX.write(workbook, { bookType: 'xlsx', type: 'array' });
  saveAs(
    new Blob([buffer], { type: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet;charset=UTF-8' }),
    `${fileName}.xlsx`
  );
};

const workbookBorder = {
  top: { style: "thin", color: { rgb: "D9E2F3" } },
  bottom: { style: "thin", color: { rgb: "D9E2F3" } },
  left: { style: "thin", color: { rgb: "D9E2F3" } },
  right: { style: "thin", color: { rgb: "D9E2F3" } },
};

const asWorkbookDate = (value) => {
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
  if (!value) return null;
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? null : date;
};

const managementCellStyle = (type = "body") => {
  if (type === "title") {
    return {
      font: { bold: true, color: { rgb: "FFFFFF" }, sz: 14 },
      fill: { fgColor: { rgb: "32145E" } },
      alignment: { horizontal: "left", vertical: "center" },
    };
  }

  if (type === "header") {
    return {
      font: { bold: true, color: { rgb: "FFFFFF" } },
      fill: { fgColor: { rgb: "4F6480" } },
      alignment: { horizontal: "center", vertical: "center", wrapText: true },
      border: workbookBorder,
    };
  }

  return {
    alignment: { vertical: "top", wrapText: true },
    border: workbookBorder,
  };
};

const cellAddress = (column, row) => XLSX.utils.encode_cell({ c: column, r: row });

const calculateColumnWidth = (header, rows) => {
  const contentWidth = rows.reduce((widest, row) => {
    const value = row?.[header];
    if (value instanceof Date) return Math.max(widest, 18);
    return Math.max(widest, String(value ?? "").length);
  }, String(header).length);
  return { wch: Math.min(42, Math.max(14, contentWidth + 2)) };
};

/**
 * Creates the formatted workbook used by the dashboard export.  It is kept
 * separate from the generic export helpers so operational/raw-data exports
 * retain their existing behaviour.
 */
export const exportDashboardManagementWorkbook = ({ metadata, sheets, fileName }) => {
  const workbook = XLSX.utils.book_new();
  const generatedAt = asWorkbookDate(metadata?.generatedAt) || new Date();
  const organizationName = metadata?.organizationName || "DigiDARA Finance";
  const currency = metadata?.currency || "INR";

  sheets.forEach((sheetDefinition) => {
    const sourceRows = Array.isArray(sheetDefinition.data) ? sheetDefinition.data : [];
    const rows = sourceRows.length
      ? sourceRows
      : [{ Status: "No records available" }];
    const headers = Object.keys(rows[0]);
    const lastColumn = Math.max(headers.length - 1, 0);
    const headerRow = 6;
    const bodyStartRow = headerRow + 1;
    const currencyColumns = new Set(sheetDefinition.currencyColumns || []);
    const percentageColumns = new Set(sheetDefinition.percentageColumns || []);
    const dateColumns = new Set(sheetDefinition.dateColumns || []);
    const summaryFormats = sheetDefinition.summaryFormats || {};

    const sheet = XLSX.utils.aoa_to_sheet([
      [`${organizationName} — ${sheetDefinition.title || sheetDefinition.sheetName}`],
      ["Organization Name", organizationName],
      ["Report Period", metadata?.reportPeriod || "Dashboard snapshot"],
      ["Generated Date/Time", generatedAt],
      ["Currency", currency],
      [],
    ]);

    XLSX.utils.sheet_add_json(sheet, rows, { origin: `A${headerRow + 1}`, skipHeader: false });
    sheet["!merges"] = [XLSX.utils.decode_range(`A1:${XLSX.utils.encode_col(lastColumn)}1`)];
    sheet["!cols"] = headers.map((header) => calculateColumnWidth(header, rows));
    sheet["!rows"] = [{ hpt: 24 }];
    sheet["!freeze"] = { xSplit: 0, ySplit: bodyStartRow, topLeftCell: `A${bodyStartRow + 1}`, activePane: "bottomLeft", state: "frozen" };
    sheet["!autofilter"] = {
      ref: `A${headerRow + 1}:${XLSX.utils.encode_col(lastColumn)}${bodyStartRow + rows.length}`,
    };

    sheet.A1.s = managementCellStyle("title");
    sheet.B2.s = { font: { bold: true }, alignment: { wrapText: true } };
    sheet.B3.s = { font: { bold: true }, alignment: { wrapText: true } };
    sheet.B4.s = { font: { bold: true } };
    sheet.B4.z = "dd-mmm-yyyy hh:mm";
    sheet.B5.s = { font: { bold: true } };
    ["A2", "A3", "A4", "A5"].forEach((address) => {
      sheet[address].s = { font: { bold: true, color: { rgb: "4F6480" } } };
    });

    headers.forEach((header, column) => {
      const address = cellAddress(column, headerRow);
      if (sheet[address]) sheet[address].s = managementCellStyle("header");
    });

    rows.forEach((row, rowIndex) => {
      headers.forEach((header, column) => {
        const address = cellAddress(column, bodyStartRow + rowIndex);
        const cell = sheet[address];
        if (!cell) return;

        cell.s = managementCellStyle();
        const format = summaryFormats[row?.Metric];
        if (currencyColumns.has(header) || format === "currency") {
          cell.z = '[$₹-en-IN]#,##0.00;[Red]-[$₹-en-IN]#,##0.00';
          cell.s.alignment = { horizontal: "right", vertical: "top" };
        } else if (percentageColumns.has(header) || format === "percentage") {
          cell.z = "0.0%";
          cell.s.alignment = { horizontal: "right", vertical: "top" };
        } else if (dateColumns.has(header) || format === "date") {
          cell.z = "dd-mmm-yyyy";
          cell.s.alignment = { horizontal: "center", vertical: "top" };
        }
      });
    });

    XLSX.utils.book_append_sheet(workbook, sheet, sheetDefinition.sheetName);
  });

  const buffer = XLSX.write(workbook, { bookType: "xlsx", type: "array", cellStyles: true });
  saveAs(
    new Blob([buffer], { type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" }),
    `${fileName}.xlsx`,
  );
};

export const exportToCSV = (data, fileName) => {
  const csv = XLSX.utils.sheet_to_csv(XLSX.utils.json_to_sheet(data));
  saveAs(new Blob([csv], { type: 'text/csv;charset=utf-8;' }), `${fileName}.csv`);
};

export const exportElementToPDF = async (elementId, fileName, title = 'Report') => {
  const element = document.getElementById(elementId);
  if (!element) throw new Error('The report is not ready to export.');
  const restoreStyles = temporarilySanitizePdfStyles();
  let canvas;
  try {
    canvas = await html2canvas(element, { scale: 1.5, useCORS: true, backgroundColor: '#ffffff', logging: false, onclone: sanitizePdfCapture });
  } finally {
    restoreStyles();
  }
  const pdf = new jsPDF('p', 'mm', 'a4');
  const pw = pdf.internal.pageSize.getWidth();
  const pageHeight = pdf.internal.pageSize.getHeight();
  const margin = 12;
  const titleHeight = 12;
  const footerHeight = 8;
  const imageWidth = pw - (margin * 2);
  const imageHeight = (canvas.height * imageWidth) / canvas.width;
  const printableHeight = pageHeight - (margin * 2) - footerHeight - titleHeight;
  const image = canvas.toDataURL('image/jpeg', 0.95);
  const pageCount = Math.max(1, Math.ceil(imageHeight / printableHeight));

  for (let page = 0; page < pageCount; page += 1) {
    if (page > 0) pdf.addPage();
    pdf.setFontSize(16);
    pdf.setTextColor(17, 24, 39);
    pdf.text(title, margin, margin);
    pdf.addImage(image, 'JPEG', margin, margin + titleHeight - (page * printableHeight), imageWidth, imageHeight);
    pdf.setFillColor(255, 255, 255);
    pdf.rect(0, pageHeight - footerHeight - 1, pw, footerHeight + 1, 'F');
    pdf.setFontSize(8);
    pdf.setTextColor(100, 116, 139);
    pdf.text('DigiDARA Finance Report', margin, pageHeight - 4);
    pdf.text(`Page ${page + 1} of ${pageCount}`, pw - margin, pageHeight - 4, { align: 'right' });
  }
  pdf.save(`${fileName}.pdf`);
};

export const exportFinanceManagementReportPDF = (report, periodLabel, fileName) => {
  const pdf = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4' });
  const pageWidth = pdf.internal.pageSize.getWidth();
  const pageHeight = pdf.internal.pageSize.getHeight();
  const margin = 14;
  const currency = (value) => `Rs. ${roundMoney(value).toLocaleString('en-IN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  const date = (value) => value ? new Date(value).toLocaleDateString('en-IN', { day: '2-digit', month: 'short', year: 'numeric' }) : 'Not set';
  const addFooter = (page, total) => {
    pdf.setFontSize(8);
    pdf.setTextColor(100, 116, 139);
    pdf.text(`DigiDARA Finance · ${periodLabel}`, margin, pageHeight - 7);
    pdf.text(`Page ${page} of ${total}`, pageWidth - margin, pageHeight - 7, { align: 'right' });
  };
  const table = (head, body, startY) => {
    autoTable(pdf, {
      startY,
      head: [head],
      body,
      margin: { left: margin, right: margin },
      styles: { fontSize: 8, cellPadding: 2.5, textColor: [30, 41, 59] },
      headStyles: { fillColor: [49, 22, 100], textColor: 255, fontStyle: 'bold' },
      alternateRowStyles: { fillColor: [248, 250, 252] },
    });
    return pdf.lastAutoTable.finalY + 8;
  };

  pdf.setFillColor(49, 22, 100);
  pdf.rect(0, 0, pageWidth, 28, 'F');
  pdf.setTextColor(255, 255, 255);
  pdf.setFontSize(18);
  pdf.setFont('helvetica', 'bold');
  pdf.text('Finance Management Report', margin, 13);
  pdf.setFontSize(10);
  pdf.setFont('helvetica', 'normal');
  pdf.text(periodLabel, margin, 20);

  pdf.setTextColor(30, 41, 59);
  pdf.setFontSize(11);
  pdf.setFont('helvetica', 'bold');
  pdf.text('Executive Summary', margin, 38);
  pdf.setFont('helvetica', 'normal');
  pdf.setFontSize(9);
  const summary = pdf.splitTextToSize(report.managementVerdict || 'No management summary is available for this period.', pageWidth - (margin * 2));
  pdf.text(summary, margin, 44);
  let y = 44 + (summary.length * 4.5) + 6;

  y = table(['Metric', 'Value'], [
    ['Revenue', currency(report.revenue)],
    ['Collected', currency(report.collected)],
    ['Outstanding', currency(report.outstanding)],
    ['Expenses', currency(report.expenses)],
    ['Net Profit / Loss', currency(report.profit)],
    ['Collection Rate', `${Number(report.collectionRate || 0).toFixed(1)}%`],
    ['Invoices / Expenses', `${report.selectedMonthInvoices || 0} / ${report.selectedMonthExpenses || 0}`],
  ], y);

  pdf.setFontSize(11);
  pdf.setFont('helvetica', 'bold');
  pdf.text('Receivable Watchlist', margin, y);
  y = table(['Invoice', 'Recipient', 'Status', 'Due Date', 'Amount'], (report.receivableWatch || []).map((item) => [item.invoiceNumber, item.name, item.status, date(item.dueDate), currency(item.amount)]), y + 4);

  pdf.setFontSize(11);
  pdf.setFont('helvetica', 'bold');
  pdf.text('Expense Watchlist', margin, y);
  y = table(['Date', 'Vendor', 'Category', 'Type', 'Amount'], (report.expenseWatch || []).map((item) => [date(item.date), item.vendor, item.category, item.type, currency(item.amount)]), y + 4);

  pdf.setFontSize(11);
  pdf.setFont('helvetica', 'bold');
  pdf.text('Top Clients', margin, y);
  table(['Client', 'Billed Value'], (report.topClients || []).map((item) => [item.name, currency(item.amount)]), y + 4);

  const pages = pdf.getNumberOfPages();
  for (let page = 1; page <= pages; page += 1) addFooter(page, pages);
  pdf.save(`${fileName}.pdf`);
};
