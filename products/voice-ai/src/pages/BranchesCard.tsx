import { MapPin, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import toast from "react-hot-toast";
import {
  useAddTenantBranch,
  useDeleteTenantBranch,
  useTenantBranches,
} from "../api/tenantKnowledgeBase";
import { getErrorMessage } from "../api/client";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Modal } from "../components/ui/Modal";
import { Skeleton } from "../components/ui/Skeleton";

const EMPTY = { name: "", city: "", address: "", phone: "", hours: "", map_url: "" };

/** Locations and contact details. Unlike documents these are never searched:
 * every branch is given to the AI on every call, so callers always get the
 * right address, phone and hours. */
export function BranchesCard() {
  const branches = useTenantBranches();
  const addBranch = useAddTenantBranch();
  const deleteBranch = useDeleteTenantBranch();
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(EMPTY);

  const set = (key: keyof typeof EMPTY) => (value: string) => setForm((f) => ({ ...f, [key]: value }));

  async function handleAdd() {
    if (!form.name.trim() || !form.city.trim() || form.address.trim().length < 5) {
      toast.error("Name, city and full address are required.");
      return;
    }
    try {
      await addBranch.mutateAsync({
        name: form.name.trim(),
        city: form.city.trim(),
        address: form.address.trim(),
        phone: form.phone.trim() || null,
        hours: form.hours.trim() || null,
        map_url: form.map_url.trim() || null,
        sort_order: branches.data?.length ?? 0,
      });
      toast.success("Location saved — your AI agent will use it on the next call.");
      setForm(EMPTY);
      setOpen(false);
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  async function handleDelete(id: number, name: string) {
    if (!confirm(`Delete the location "${name}"?`)) return;
    try {
      await deleteBranch.mutateAsync(id);
      toast.success("Location deleted.");
    } catch (error) {
      toast.error(getErrorMessage(error));
    }
  }

  const fields: { key: keyof typeof EMPTY; label: string; placeholder: string }[] = [
    { key: "name", label: "Name", placeholder: "Head office" },
    { key: "city", label: "City", placeholder: "Trichy" },
    { key: "address", label: "Full address", placeholder: "2nd floor, Periyasamy Tower, near Chathiram Bus Stand, Trichy 620002" },
    { key: "phone", label: "Phone (optional)", placeholder: "+91 95004 06945" },
    { key: "hours", label: "Hours (optional)", placeholder: "Mon–Fri 9:30–7:30, Sat 10–6, Sun closed" },
    { key: "map_url", label: "Map link (optional, for sharing on WhatsApp)", placeholder: "https://maps.google.com/..." },
  ];

  return (
    <Card className="mb-6">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <p className="label">Locations and contact</p>
          <p className="text-xs text-slate-500">
            Always known to your AI agent on every call — never searched. With several branches it asks which city
            the caller is near.
          </p>
        </div>
        <Button onClick={() => setOpen(true)}>
          <Plus size={16} /> Add location
        </Button>
      </div>
      {branches.isLoading ? (
        <Skeleton className="h-14" />
      ) : !branches.data?.length ? (
        <p className="text-sm text-slate-400">
          No locations yet. Add your office address so callers always get it on the first ask.
        </p>
      ) : (
        <div className="space-y-2">
          {branches.data.map((branch) => (
            <div key={branch.id} className="org-kb-doc-row">
              <span className="text-indigo-600">
                <MapPin size={16} />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-bold text-slate-900">
                  {branch.name} · {branch.city}
                </p>
                <p className="text-xs text-slate-500">
                  {branch.address}
                  {branch.phone ? ` · ${branch.phone}` : ""}
                  {branch.hours ? ` · ${branch.hours}` : ""}
                </p>
              </div>
              <button className="icon-btn flex-shrink-0" title="Delete" onClick={() => handleDelete(branch.id, branch.name)}>
                <Trash2 size={15} />
              </button>
            </div>
          ))}
        </div>
      )}

      <Modal title="Add a location" open={open} onClose={() => setOpen(false)}>
        <div className="space-y-4">
          {fields.map(({ key, label, placeholder }) => (
            <label key={key}>
              <span className="label">{label}</span>
              <input className="field" placeholder={placeholder} value={form[key]} onChange={(e) => set(key)(e.target.value)} />
            </label>
          ))}
          <Button onClick={handleAdd} disabled={addBranch.isPending} className="w-full">
            {addBranch.isPending ? "Saving…" : "Save location"}
          </Button>
        </div>
      </Modal>
    </Card>
  );
}
