import React, { useEffect, useRef, useState } from "react";
import { FiBriefcase, FiSave, FiUpload } from "react-icons/fi";
import { getCompanyProfile, updateCompanyProfile } from "../services/settingsService";
import { useAuth } from "../../../context/AuthContext";

const DEFAULT_COMPANY_PROFILE = {
  companyName: "DigiDARA Technologies",
  email: "info@digidaratechnologies.com",
  phone: "+91 98765 43210",
  gst: "29ABCDE1234F1Z5",
  website: "https://digidaratechnologies.com",
  address: "Chennai, Tamil Nadu, India - 600001",
};

function CompanyProfile() {
  const { user } = useAuth();
  const isAdmin = user?.role === "Admin";
  const [form, setForm] = useState(DEFAULT_COMPANY_PROFILE);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [logoPreview, setLogoPreview] = useState("");
  const logoInputRef = useRef(null);

  useEffect(() => {
    let active = true;

    const loadCompanyProfile = async () => {
      try {
        const profile = await getCompanyProfile();
        if (!active) return;
        setForm({ ...DEFAULT_COMPANY_PROFILE, ...profile });
      } catch (err) {
        if (!active) return;
        setError(err.response?.data?.message || "Unable to load company profile.");
      } finally {
        if (active) setLoading(false);
      }
    };

    loadCompanyProfile();

    return () => {
      active = false;
    };
  }, []);

  const handleChange = (event) => {
    setMessage("");
    setError("");
    setForm({ ...form, [event.target.name]: event.target.value });
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setMessage("");
    setError("");

    try {
      const profile = await updateCompanyProfile(form);
      setForm({ ...DEFAULT_COMPANY_PROFILE, ...profile });
      setMessage("Company profile updated successfully.");
    } catch (err) {
      setError(err.response?.data?.message || "Unable to save company profile.");
    } finally {
      setSaving(false);
    }
  };

  const handleLogoSelect = (event) => {
    const file = event.target.files?.[0];
    setMessage("");
    setError("");
    if (!file) return;
    if (!["image/png", "image/jpeg"].includes(file.type)) {
      setError("Please select a PNG or JPG logo.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setError("Logo size should be 2 MB or less.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setLogoPreview(String(reader.result || ""));
      setMessage("Logo preview selected. Save company details after confirming the preview.");
    };
    reader.readAsDataURL(file);
  };

  const inputCls = "px-4 py-2.5 border border-[var(--border)] rounded-xl text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)] focus:border-[var(--purple-600)] transition-all placeholder:text-slate-400 font-semibold";

  return (
    <div className="max-w-3xl space-y-8 pb-8 animate-fade-in">
      <div className="rounded-[20px] border border-[var(--border)] bg-white p-6 shadow-[0_14px_38px_-34px_rgba(36,21,72,0.2)]">
        <h1 className="mb-2 text-3xl font-black tracking-tight text-slate-950">Company Profile</h1>
        <p className="font-medium text-slate-500">Update your business details used across invoices and reports.</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-8 rounded-[20px] border border-[var(--border)] bg-white p-8 shadow-[0_18px_46px_-40px_rgba(36,21,72,0.24)]">
        <div className="flex items-center gap-6">
          <div className="flex h-20 w-20 shrink-0 items-center justify-center overflow-hidden rounded-2xl border-2 border-dashed border-[var(--border)] bg-[#ECE6FB]">
            {logoPreview ? <img src={logoPreview} alt="Company logo preview" className="h-full w-full object-cover" /> : <FiBriefcase size={28} className="text-[var(--purple-600)]" />}
          </div>
          <div>
            <p className="mb-1 font-black text-slate-950">Company Logo</p>
            <p className="mb-3 text-sm text-slate-500">PNG or JPG, max 2 MB. Appears on all invoices.</p>
            <input ref={logoInputRef} type="file" accept="image/png,image/jpeg" className="sr-only" onChange={handleLogoSelect} disabled={loading || saving || !isAdmin} />
            <button type="button" onClick={() => logoInputRef.current?.click()} disabled={loading || saving || !isAdmin} className="flex items-center gap-2 rounded-lg border border-[var(--border)] px-4 py-2 text-sm font-bold text-slate-700 transition-colors hover:border-[var(--border)] hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)] disabled:cursor-not-allowed disabled:opacity-60">
              <FiUpload size={15} /> Upload Logo
            </button>
          </div>
        </div>

        <div className="border-t border-[var(--border)]" />

        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          {[
            { label: "Company Name", name: "companyName", type: "text" },
            { label: "Company Email", name: "email", type: "email" },
            { label: "Phone Number", name: "phone", type: "tel" },
            { label: "GST Number", name: "gst", type: "text" },
            { label: "Website URL", name: "website", type: "url" },
          ].map(({ label, name, type }) => (
            <div key={name} className="flex flex-col gap-1.5">
              <label className="text-xs font-bold uppercase tracking-wider text-slate-700">{label}</label>
              <input type={type} name={name} value={form[name] || ""} onChange={handleChange} className={inputCls} disabled={loading || saving || !isAdmin} required={name === "companyName" || name === "email"} />
            </div>
          ))}

          <div className="flex flex-col gap-1.5 md:col-span-2">
            <label className="text-xs font-bold uppercase tracking-wider text-slate-700">Business Address</label>
            <textarea name="address" value={form.address || ""} onChange={handleChange} rows={3} className={`${inputCls} resize-none`} disabled={loading || saving || !isAdmin} />
          </div>
        </div>

        {(message || error) && (
          <div className={`rounded-xl border px-4 py-3 text-sm font-bold ${error ? "border-rose-200 bg-rose-50 text-rose-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"}`}>
            {error || message}
          </div>
        )}

        <div className="flex justify-end pt-2">
          <button type="submit" disabled={loading || saving || !isAdmin} className="flex items-center gap-2 rounded-xl bg-[#674BD8] px-6 py-2.5 font-bold text-white shadow-sm transition-colors hover:bg-[#5A3FC8] disabled:cursor-not-allowed disabled:opacity-70">
            <FiSave size={16} /> {saving ? "Saving..." : isAdmin ? "Save Changes" : "Administrator access required"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default CompanyProfile;
