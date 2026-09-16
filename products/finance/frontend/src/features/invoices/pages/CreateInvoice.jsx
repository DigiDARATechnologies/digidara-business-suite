import React from "react";
import { useNavigate } from "react-router-dom";
import { FiArrowLeft } from "react-icons/fi";
import InvoiceForm from "../components/InvoiceForm";
import { createInvoice } from "../services/invoiceService";
import { useToast } from "../../../context/ToastContext";
import PageHeader from "../../../components/ui/PageHeader";
import ActionButton from "../../../components/ui/ActionButton";

export default function CreateInvoice() {
  const navigate = useNavigate();
  const { addToast } = useToast();

  const handleSubmit = async (payload) => {
    await createInvoice(payload);
    addToast("Invoice created successfully", "success");
    navigate("/invoice");
  };

  return (
    <div className="space-y-6 animate-fade-in">
      <PageHeader
        eyebrow="Invoice Workspace"
        title="Create Invoice"
        description="Prepare a new client invoice with line items, tax, and payment terms."
        actions={
          <ActionButton type="button" variant="secondary" icon={FiArrowLeft} onClick={() => navigate("/invoice")}>
            Back to Invoices
          </ActionButton>
        }
      />

      <div className="enterprise-card border-[var(--border)] bg-white p-6">
        <InvoiceForm
          onSubmit={handleSubmit}
          onCancel={() => navigate("/invoice")}
        />
      </div>
    </div>
  );
}
