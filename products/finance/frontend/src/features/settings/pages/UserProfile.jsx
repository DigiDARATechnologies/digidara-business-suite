import React, { useEffect, useRef, useState } from "react";
import { FiCamera, FiSave, FiX } from "react-icons/fi";
import { useAuth } from "../../../context/AuthContext";

function UserProfile() {
  const { user, updateProfile, loading } = useAuth();
  const [form, setForm] = useState({
    name: user?.username || "DigiDARA Admin",
    email: user?.email || "admin@digidaratechnologies.com",
    role: user?.role || "Super Admin",
    phone: user?.phone || "",
  });
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [avatarPreview, setAvatarPreview] = useState("");
  const avatarInputRef = useRef(null);

  useEffect(() => {
    setForm({
      name: user?.username || "DigiDARA Admin",
      email: user?.email || "admin@digidaratechnologies.com",
      role: user?.role || "Super Admin",
      phone: user?.phone || "",
    });
  }, [user]);

  const handleChange = (event) => {
    setMessage("");
    setError("");
    setForm({ ...form, [event.target.name]: event.target.value });
  };

  const handleReset = () => {
    setForm({
      name: user?.username || "DigiDARA Admin",
      email: user?.email || "admin@digidaratechnologies.com",
      role: user?.role || "Super Admin",
      phone: user?.phone || "",
    });
    setMessage("");
    setError("");
    setAvatarPreview("");
  };

  const handleAvatarSelect = (event) => {
    const file = event.target.files?.[0];
    setMessage("");
    setError("");
    if (!file) return;
    if (!["image/png", "image/jpeg"].includes(file.type)) {
      setError("Please select a PNG or JPG profile image.");
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setError("Profile image size should be 2 MB or less.");
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      setAvatarPreview(String(reader.result || ""));
      setMessage("Profile image preview selected.");
    };
    reader.readAsDataURL(file);
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setMessage("");
    setError("");

    const result = await updateProfile({
      username: form.name,
      email: form.email,
      phone: form.phone,
    });

    if (result.success) {
      setMessage("Profile updated successfully.");
    } else {
      setError(result.message);
    }
  };

  const initials = form.name?.split(" ").map((name) => name[0]).join("").toUpperCase().slice(0, 2) || "DA";
  const inputCls = "px-4 py-2.5 border border-[var(--border)] rounded-xl text-sm text-slate-900 bg-white focus:outline-none focus:ring-2 focus:ring-[var(--purple-500)] focus:border-[var(--purple-600)] transition-all font-semibold";

  return (
    <div className="max-w-2xl space-y-8 pb-8 animate-fade-in">
      <div className="rounded-[20px] border border-[var(--border)] bg-white p-6 shadow-[0_14px_38px_-34px_rgba(36,21,72,0.2)]">
        <h1 className="mb-2 text-3xl font-black tracking-tight text-slate-950">User Profile</h1>
        <p className="font-medium text-slate-500">Manage your personal account details.</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-8 rounded-[20px] border border-[var(--border)] bg-white p-8 shadow-[0_18px_46px_-40px_rgba(36,21,72,0.24)]">
        <div className="flex items-center gap-6">
          <div className="group relative shrink-0">
            <div className="flex h-20 w-20 items-center justify-center overflow-hidden rounded-full bg-[#674BD8] text-2xl font-black text-white shadow-sm">
              {avatarPreview ? <img src={avatarPreview} alt="Profile preview" className="h-full w-full object-cover" /> : initials}
            </div>
            <input ref={avatarInputRef} type="file" accept="image/png,image/jpeg" className="sr-only" onChange={handleAvatarSelect} />
            <button type="button" onClick={() => avatarInputRef.current?.click()} className="absolute inset-0 flex items-center justify-center rounded-full bg-slate-950/45 opacity-0 transition-opacity group-hover:opacity-100" aria-label="Select profile image">
              <FiCamera className="text-white" size={20} />
            </button>
          </div>
          <div>
            <p className="mb-0.5 text-xl font-black text-slate-950">{form.name}</p>
            <span className="inline-block rounded-full border border-[var(--border)] bg-[var(--purple-100)] px-2.5 py-1 text-xs font-bold text-[var(--purple-600)]">{form.role}</span>
          </div>
        </div>

        <div className="border-t border-[var(--border)]" />

        <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
          {[
            { label: "Full Name", name: "name", type: "text" },
            { label: "Role", name: "role", type: "text" },
            { label: "Email Address", name: "email", type: "email" },
            { label: "Mobile Phone", name: "phone", type: "tel", required: false },
          ].map(({ label, name, type, required = true }) => (
            <div key={name} className="flex flex-col gap-1.5">
              <label className="text-xs font-bold uppercase tracking-wider text-slate-700">{label}</label>
              <input type={type} name={name} value={form[name]} onChange={handleChange} className={`${inputCls} ${name === "role" ? "cursor-not-allowed bg-slate-100 text-slate-500" : ""}`} required={required} readOnly={name === "role"} aria-describedby={name === "role" ? "role-help" : undefined} />
              {name === "role" && <p id="role-help" className="text-xs text-slate-500">Role changes require an administrator.</p>}
            </div>
          ))}
        </div>

        {(message || error) && (
          <div className={`rounded-xl border px-4 py-3 text-sm font-bold ${error ? "border-rose-200 bg-rose-50 text-rose-700" : "border-emerald-200 bg-emerald-50 text-emerald-700"}`}>
            {error || message}
          </div>
        )}

        <div className="flex justify-end gap-3 pt-2">
          <button type="button" onClick={handleReset} className="flex items-center gap-2 rounded-xl border border-[var(--border)] px-5 py-2.5 text-sm font-bold text-slate-600 transition-colors hover:border-[var(--border)] hover:bg-[var(--purple-100)] hover:text-[var(--purple-700)]">
            <FiX size={15} /> Cancel
          </button>
          <button type="submit" disabled={loading} className="flex items-center gap-2 rounded-xl bg-[#674BD8] px-6 py-2.5 font-bold text-white shadow-sm transition-colors hover:bg-[#5A3FC8] disabled:cursor-not-allowed disabled:opacity-70">
            <FiSave size={15} /> {loading ? "Updating..." : "Update Profile"}
          </button>
        </div>
      </form>
    </div>
  );
}

export default UserProfile;
