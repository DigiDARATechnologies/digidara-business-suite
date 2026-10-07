import React, { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { FiArrowLeft, FiDownload, FiFileText, FiPrinter } from "react-icons/fi";
import Loader from "../../../components/common/Loader";
import PageHeader from "../../../components/ui/PageHeader";
import ActionButton from "../../../components/ui/ActionButton";
import { getInvoiceById } from "../services/invoiceService";
import { getCompanyProfile } from "../../settings/services/settingsService";
import {
  exportInvoicePDF,
  formatInvoiceDate,
  getCleanSignatureDataUrl,
  getInvoiceFinancials,
} from "../../../utils/exportUtils";
import { useToast } from "../../../context/ToastContext";

const money = (value) => Number(value || 0).toLocaleString("en-IN", {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

export default function InvoicePreview() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { addToast } = useToast();
  const [invoice, setInvoice] = useState(null);
  const [companyProfile, setCompanyProfile] = useState({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [signatureMissing, setSignatureMissing] = useState(false);
  const [signatureSrc, setSignatureSrc] = useState("");

  useEffect(() => {
    const fetchData = async () => {
      setLoading(true);
      setError("");
      try {
        const [fetchedInvoice, fetchedProfile] = await Promise.all([
          getInvoiceById(id),
          getCompanyProfile().catch(() => ({})),
        ]);
        setInvoice(fetchedInvoice);
        setCompanyProfile(fetchedProfile);
      } catch (err) {
        setError(err.response?.data?.message || "Unable to load invoice preview.");
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, [id]);

  useEffect(() => {
    let active = true;

    getCleanSignatureDataUrl().then((dataUrl) => {
      if (!active) return;
      if (dataUrl) {
        setSignatureSrc(dataUrl);
        setSignatureMissing(false);
      } else {
        setSignatureMissing(true);
      }
    });

    return () => {
      active = false;
    };
  }, []);

  const financials = useMemo(() => getInvoiceFinancials(invoice || {}), [invoice]);

  const handleDownload = async () => {
    if (!invoice) return;
    await exportInvoicePDF(invoice, companyProfile);
    addToast("Invoice PDF downloaded", "success");
  };

  if (loading) return <Loader text="Loading invoice preview..." />;

  if (error) {
    return (
      <div className="enterprise-card p-8 text-center animate-fade-in">
        <FiFileText className="mx-auto mb-4 text-slate-300" size={44} />
        <h1 className="mb-2 text-2xl font-bold text-slate-900">{error}</h1>
        <p className="mb-6 text-slate-500">Return to the invoice list and choose an available invoice.</p>
        <ActionButton onClick={() => navigate("/invoice")}>Back to Invoice List</ActionButton>
      </div>
    );
  }

  const billToDetails = [
    ["Name", invoice.clientName || invoice.studentName],
    ["Company", invoice.clientCompany || invoice.companyName],
    ["Email", invoice.clientEmail || invoice.email],
    ["Phone", invoice.clientPhone || invoice.phone],
    ["GSTIN", invoice.clientGST || invoice.gstin],
    ["Address", invoice.clientAddress || invoice.address],
  ].filter(([, value]) => Boolean(value));

  return (
    <div className="space-y-6 animate-fade-in">
      <div className="print:hidden">
        <PageHeader
          eyebrow="Invoice review"
          title="Invoice preview"
          description="Formal tax invoice preview matching the downloadable PDF layout."
          actions={
            <>
              <ActionButton variant="secondary" icon={FiArrowLeft} onClick={() => navigate("/invoice")}>Back to Invoice List</ActionButton>
              <ActionButton variant="secondary" icon={FiPrinter} onClick={() => window.print()}>Print</ActionButton>
              <ActionButton onClick={handleDownload} icon={FiDownload}>Download PDF</ActionButton>
            </>
          }
        />
      </div>

      <section className="mx-auto w-full max-w-[794px] overflow-x-auto bg-white p-4 sm:p-6 text-black shadow-[0_18px_46px_-38px_rgba(15,23,42,0.45)] print:overflow-visible print:p-0 print:shadow-none">
        <div id="invoice-print-preview" className="min-h-[1120px] min-w-[740px] border border-neutral-700 text-[11px] leading-snug">
          <div className="grid min-h-[158px] grid-cols-[142px_1fr_186px] border-b border-neutral-700">
            <div className="flex items-center justify-center p-2">
              {companyProfile.logoDataUrl ? <img src={companyProfile.logoDataUrl} alt={`${companyProfile.companyName || "Company"} logo`} className="h-[136px] w-[136px] object-contain" /> : null}
            </div>
            <div className="p-4">
              <h2 className="whitespace-nowrap text-[16px] font-black leading-tight">{companyProfile.companyName || companyProfile.name || "Finance Team"}</h2>
              <div className="mt-3 space-y-1 text-[10px] font-medium leading-snug text-neutral-800">
                <p>{companyProfile.address}</p>
                <p><span className="font-bold">GSTIN:</span> {companyProfile.gstin || companyProfile.gst || "Not registered"}</p>
                <p><span className="font-bold">Contact:</span> {companyProfile.phone} · {companyProfile.email}</p>
                <p>{(companyProfile.website || "").replace(/^https?:\/\//, "").replace(/\/$/, "")}</p>
              </div>
            </div>
            <div className="flex items-end justify-end p-3">
              <h1 className="text-[29px] font-bold tracking-normal">TAX INVOICE</h1>
            </div>
          </div>

          <div className="h-[74px] border-b border-neutral-700">
            <div className="space-y-1 p-2">
              <p><span className="inline-block w-32">Invoice Number</span><span className="font-black">: {invoice.invoiceNumber || "Draft"}</span></p>
              <p><span className="inline-block w-32">Invoice Date</span><span className="font-black">: {formatInvoiceDate(invoice.issueDate)}</span></p>
              <p><span className="inline-block w-32">Terms</span><span className="font-black">: {invoice.terms || "Due on Receipt"}</span></p>
              <p><span className="inline-block w-32">Due Date</span><span className="font-black">: {formatInvoiceDate(invoice.dueDate)}</span></p>
            </div>
          </div>

          <div className="border-b border-neutral-700">
            <div className="border-b border-neutral-700 bg-neutral-100 px-2 py-1.5 font-black">Bill To</div>
            <div className="min-h-[76px] px-2 py-2">
              {billToDetails.length ? (
                <div className="grid grid-cols-[72px_1fr] gap-x-3 gap-y-0.5">
                  {billToDetails.map(([label, value]) => (
                    <React.Fragment key={label}>
                      <span className="font-semibold text-neutral-600">{label}</span>
                      <span className="break-words font-bold">{value}</span>
                    </React.Fragment>
                  ))}
                </div>
              ) : <p className="font-semibold text-neutral-500">Billing information not recorded</p>}
            </div>
          </div>

          <table className="w-full table-fixed border-collapse">
            <thead>
              <tr className="bg-neutral-100">
                <th rowSpan="2" className="w-[42px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-center">S.No</th>
                <th rowSpan="2" className="w-[146px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-left">Item & Description</th>
                <th rowSpan="2" className="w-[76px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-left">HSN/SAC</th>
                <th rowSpan="2" className="w-[82px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-right">Rate</th>
                <th colSpan="2" className="border-b border-r border-neutral-700 px-1.5 py-1.5 text-center">CGST</th>
                <th colSpan="2" className="border-b border-r border-neutral-700 px-1.5 py-1.5 text-center">SGST</th>
                <th rowSpan="2" className="w-[82px] border-b border-neutral-700 px-1.5 py-1.5 text-right">Amount</th>
              </tr>
              <tr className="bg-neutral-100">
                <th className="w-[42px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-center">%</th>
                <th className="w-[74px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-right">Amt</th>
                <th className="w-[42px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-center">%</th>
                <th className="w-[74px] border-b border-r border-neutral-700 px-1.5 py-1.5 text-right">Amt</th>
              </tr>
            </thead>
            <tbody>
              {financials.items.map((item) => (
                <tr key={`${item.index}-${item.description}`} className="min-h-[42px] align-top">
                  <td className="border-r border-neutral-700 px-1.5 py-2 text-center">{item.index}</td>
                  <td className="border-r border-neutral-700 px-1.5 py-2 font-semibold">{item.description}</td>
                  <td className="border-r border-neutral-700 px-1.5 py-2">{item.hsnSac}</td>
                  <td className="border-r border-neutral-700 px-1.5 py-2 text-right">{money(item.rate)}</td>
                  <td className="border-r border-neutral-700 px-1.5 py-2 text-center">{item.cgstPercent}%</td>
                  <td className="border-r border-neutral-700 px-1.5 py-2 text-right">{money(item.cgstAmount)}</td>
                  <td className="border-r border-neutral-700 px-1.5 py-2 text-center">{item.sgstPercent}%</td>
                  <td className="border-r border-neutral-700 px-1.5 py-2 text-right">{money(item.sgstAmount)}</td>
                  <td className="px-1.5 py-2 text-right font-semibold">{invoice.currency} {money(item.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>

          <div className="grid min-h-[280px] grid-cols-[1fr_344px] border-t border-neutral-700">
            <div className="border-r border-neutral-700 p-2.5">
              <p className="font-black">Amount in Words</p>
              <p className="mt-1 font-black italic">{financials.amountWords}</p>
            </div>
            <div>
              <div className="border-b border-neutral-700 px-3 py-2">
                {[
                  ["Sub Total", financials.subtotal],
                  ["CGST9 (9%)", financials.cgst],
                  ["SGST9 (9%)", financials.sgst],
                  ["Adjustment", financials.adjustment],
                  ["Total", financials.grandTotal],
                  ["Payment Made", financials.paymentMade],
                  ["Balance Due", financials.balanceDue],
                ].map(([label, value]) => (
                  <div key={label} className={`flex justify-end gap-10 py-0.5 ${label === "Total" || label === "Balance Due" ? "font-black" : ""}`}>
                    <span className="w-28 text-right">{label}</span>
                    <span className={`w-24 text-right ${label === "Payment Made" && value > 0 ? "text-red-600" : ""}`}>
                      {money(value)}
                    </span>
                  </div>
                ))}
              </div>
              <div className="flex h-[142px] flex-col items-center justify-center">
                <div className="flex h-[72px] items-end justify-center">
                  {signatureSrc && !signatureMissing ? (
                    <img
                      src={signatureSrc}
                      alt="Authorized handwritten signature"
                      className="max-h-[66px] w-[184px] object-contain"
                      onError={() => setSignatureMissing(true)}
                    />
                  ) : (
                    <div className="mb-2 w-[170px] border-b border-black" />
                  )}
                </div>
                <p className="mt-1 text-[9px] font-black">Authorized Signature</p>
                <p className="text-[9px] font-black">{companyProfile.founder || ""}</p>
                <p className="text-[8px]">{companyProfile.founderTitle || ""}</p>
                <p className="text-[8px]">{companyProfile.companyName || companyProfile.name || "Finance Team"}</p>
              </div>
            </div>
          </div>
          <div className="border-t border-neutral-700 px-4 py-3 text-center">
            <p className="text-[12px] font-black">Thank you for your business.</p>
            <p className="mt-0.5 text-[9px] font-medium text-neutral-600">We appreciate your trust and look forward to serving you again.</p>
          </div>
        </div>
      </section>
    </div>
  );
}
