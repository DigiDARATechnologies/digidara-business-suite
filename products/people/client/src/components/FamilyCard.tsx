import { useState, useEffect, useMemo } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import {
    Select,
    SelectContent,
    SelectItem,
    SelectTrigger,
    SelectValue,
} from "@/components/ui/select";
import { Pencil, Trash2, Plus, X, Save, Cake, Heart, Users, Baby, Briefcase } from "lucide-react";
import { toast } from "sonner";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

interface FamilyMember {
    id: number;
    employee_id?: number;
    name: string;
    relationship: string;
    date_of_birth?: string | null;
    anniversary_date?: string | null;
    notes?: string | null;
    gender?: string | null;
    occupation?: string | null;
    is_dependent?: number | boolean;
}

interface FamilyCardProps {
    employeeId?: number;
    maritalStatus?: string | null;
    dob?: string | null;
    employeeName?: string;
    onMaritalStatusChange?: (value: string) => void;
}

const MARITAL_STATUSES = ["Single", "Married", "Divorced", "Widowed", "Separated"] as const;

const RELATIONSHIPS = [
    "Husband", "Wife", "Spouse", "Son", "Daughter", "Child",
    "Father", "Mother", "Parent", "Brother", "Sister", "Sibling", "Other",
] as const;

const SPOUSE_RELS = new Set(["Husband", "Wife", "Spouse"]);
const CHILD_RELS = new Set(["Son", "Daughter", "Child"]);

const relationshipBadgeClass: Record<string, string> = {
    Husband: "bg-blue-50 text-blue-700 border-blue-200",
    Wife: "bg-pink-50 text-pink-700 border-pink-200",
    Spouse: "bg-rose-50 text-rose-700 border-rose-200",
    Son: "bg-cyan-50 text-cyan-700 border-cyan-200",
    Daughter: "bg-fuchsia-50 text-fuchsia-700 border-fuchsia-200",
    Child: "bg-indigo-50 text-indigo-700 border-indigo-200",
};
const defaultBadge = "bg-gray-50 text-gray-700 border-gray-200";

/** Parse YYYY-MM-DD (optionally with time) without timezone drift. */
function parseDate(dateStr: string): Date | null {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(dateStr);
    if (!m) return null;
    return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
}

function formatDayMonth(dateStr: string): string {
    const d = parseDate(dateStr);
    return d ? d.toLocaleDateString("en-GB", { day: "numeric", month: "long" }) : dateStr;
}

function ageFrom(dateStr?: string | null): number | null {
    const d = dateStr ? parseDate(dateStr) : null;
    if (!d) return null;
    const now = new Date();
    let age = now.getFullYear() - d.getFullYear();
    if (now.getMonth() < d.getMonth() || (now.getMonth() === d.getMonth() && now.getDate() < d.getDate())) age--;
    return age >= 0 ? age : null;
}

/** Days until the next yearly occurrence (0 = today). Null if invalid. */
function daysUntil(dateStr?: string | null): number | null {
    const raw = dateStr ? parseDate(dateStr) : null;
    if (!raw) return null;
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const at = (y: number) => {
        const c = new Date(y, raw.getMonth(), raw.getDate());
        // Feb 29 in a non-leap year rolls into March; pin it to Feb 28 (matches backend).
        return c.getMonth() !== raw.getMonth() ? new Date(y, raw.getMonth(), 28) : c;
    };
    let next = at(today.getFullYear());
    if (next < today) next = at(today.getFullYear() + 1);
    return Math.round((next.getTime() - today.getTime()) / 86400000);
}

function countdownLabel(days: number | null): string {
    if (days === null) return "";
    if (days === 0) return "Today";
    if (days === 1) return "Tomorrow";
    return `${days} days to go`;
}

const emptyForm = {
    name: "",
    relationship: "Spouse",
    gender: "",
    date_of_birth: "",
    anniversary_date: "",
    occupation: "",
    is_dependent: false,
    notes: "",
};

function MemberCard({ member, onEdit, onDelete }: { member: FamilyMember; onEdit: () => void; onDelete: () => void }) {
    const bdayDays = daysUntil(member.date_of_birth);
    const annivDays = SPOUSE_RELS.has(member.relationship) ? daysUntil(member.anniversary_date) : null;
    const age = ageFrom(member.date_of_birth);
    const soon = (d: number | null) => d !== null && d <= 30;

    return (
        <div className="rounded-xl border border-[#E5E7EB] bg-white p-4 hover:shadow-md transition-shadow">
            <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                    <p className="font-semibold text-[#1F2937] truncate">{member.name}</p>
                    <div className="flex flex-wrap items-center gap-1.5 mt-1">
                        <Badge variant="outline" className={`text-xs font-medium shadow-none ${relationshipBadgeClass[member.relationship] || defaultBadge}`}>
                            {member.relationship}
                        </Badge>
                        {age !== null && <span className="text-xs text-[#6B7280]">{age} yrs</span>}
                        {!!member.is_dependent && (
                            <Badge variant="outline" className="text-[10px] bg-amber-50 text-amber-700 border-amber-200 shadow-none">Dependent</Badge>
                        )}
                    </div>
                </div>
                <div className="flex items-center gap-1 shrink-0">
                    <Button variant="ghost" size="sm" onClick={onEdit} aria-label="Edit" className="h-8 w-8 p-0 text-[#6B7280] hover:text-[#2456E5] hover:bg-[#2456E5]/10 rounded-lg">
                        <Pencil className="h-4 w-4" />
                    </Button>
                    <Button variant="ghost" size="sm" onClick={onDelete} aria-label="Delete" className="h-8 w-8 p-0 text-[#6B7280] hover:text-red-600 hover:bg-red-50 rounded-lg">
                        <Trash2 className="h-4 w-4" />
                    </Button>
                </div>
            </div>

            <dl className="mt-3 grid grid-cols-1 gap-1.5 text-xs text-[#4B5563] border-t border-[#F3F4F6] pt-3">
                {member.occupation && (
                    <div className="flex items-center gap-2"><Briefcase className="h-3.5 w-3.5 text-[#9CA3AF]" /> {member.occupation}</div>
                )}
                <div className="flex items-center gap-2 flex-wrap">
                    <Cake className="h-3.5 w-3.5 text-pink-500" />
                    {member.date_of_birth ? (
                        <>
                            <span>Birthday: {formatDayMonth(member.date_of_birth)}</span>
                            {soon(bdayDays) && (
                                <Badge className="bg-pink-100 text-pink-700 border-none text-[10px] font-semibold">{countdownLabel(bdayDays)}</Badge>
                            )}
                        </>
                    ) : (
                        <span className="italic text-[#9CA3AF]">Birthday not added</span>
                    )}
                </div>
                {SPOUSE_RELS.has(member.relationship) && member.anniversary_date && (
                    <div className="flex items-center gap-2 flex-wrap">
                        <Heart className="h-3.5 w-3.5 text-purple-500" />
                        <span>Anniversary: {formatDayMonth(member.anniversary_date)}</span>
                        {soon(annivDays) && (
                            <Badge className="bg-purple-100 text-purple-700 border-none text-[10px] font-semibold">{countdownLabel(annivDays)}</Badge>
                        )}
                    </div>
                )}
            </dl>
            {member.notes && <p className="mt-3 text-xs text-[#6B7280] bg-[#F9FAFB] p-2 rounded-lg">{member.notes}</p>}
        </div>
    );
}

export function FamilyCard({ employeeId, maritalStatus, dob, employeeName, onMaritalStatusChange }: FamilyCardProps) {
    const [familyMembers, setFamilyMembers] = useState<FamilyMember[]>([]);
    const [loading, setLoading] = useState(true);
    const [isAddingNew, setIsAddingNew] = useState(false);
    const [editingId, setEditingId] = useState<number | null>(null);
    const [form, setForm] = useState({ ...emptyForm });
    const [saving, setSaving] = useState(false);
    const [marital, setMarital] = useState<string>(maritalStatus || "");
    const [savingMarital, setSavingMarital] = useState(false);

    useEffect(() => { setMarital(maritalStatus || ""); }, [maritalStatus]);

    useEffect(() => {
        fetchMembers();
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [employeeId]);

    const fetchMembers = async () => {
        setLoading(true);
        try {
            const url = employeeId ? `/api/family?employee_id=${employeeId}` : "/api/family";
            const res = await fetchWithAuth(url);
            const json = await res.json();
            if (json.success) setFamilyMembers(json.data || []);
            else toast.error(json.message || "Failed to load family members");
        } catch {
            toast.error("Failed to load family members");
        } finally {
            setLoading(false);
        }
    };

    const handleMaritalChange = async (value: string) => {
        if (!employeeId) return;
        const previous = marital;
        setMarital(value);
        setSavingMarital(true);
        try {
            const res = await fetchWithAuth(`/api/employees/${employeeId}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ marital_status: value }),
            });
            const json = await res.json().catch(() => ({}));
            if (res.ok && json.success !== false) {
                toast.success("Marital status updated");
                onMaritalStatusChange?.(value);
            } else {
                setMarital(previous);
                toast.error(json.message || "Could not update marital status");
            }
        } catch {
            setMarital(previous);
            toast.error("Could not update marital status");
        } finally {
            setSavingMarital(false);
        }
    };

    const handleAdd = (relationship?: string) => {
        setForm({ ...emptyForm, relationship: relationship || (marital === "Married" ? "Spouse" : "Child") });
        setEditingId(null);
        setIsAddingNew(true);
    };

    const handleEdit = (member: FamilyMember) => {
        setForm({
            name: member.name,
            relationship: member.relationship,
            gender: member.gender ?? "",
            date_of_birth: member.date_of_birth ? member.date_of_birth.substring(0, 10) : "",
            anniversary_date: member.anniversary_date ? member.anniversary_date.substring(0, 10) : "",
            occupation: member.occupation ?? "",
            is_dependent: !!member.is_dependent,
            notes: member.notes ?? "",
        });
        setEditingId(member.id);
        setIsAddingNew(false);
    };

    const handleCancel = () => {
        setIsAddingNew(false);
        setEditingId(null);
        setForm({ ...emptyForm });
    };

    const handleRelationshipChange = (v: string) => {
        setForm((p) => ({
            ...p,
            relationship: v,
            gender: p.gender || (v === "Husband" || v === "Son" || v === "Father" || v === "Brother" ? "Male"
                : v === "Wife" || v === "Daughter" || v === "Mother" || v === "Sister" ? "Female" : ""),
            is_dependent: CHILD_RELS.has(v) ? true : p.is_dependent,
            anniversary_date: SPOUSE_RELS.has(v) ? p.anniversary_date : "",
        }));
    };

    const handleSave = async () => {
        if (!form.name.trim()) {
            toast.error("Family member name is required");
            return;
        }
        const today = new Date().toISOString().substring(0, 10);
        if (form.date_of_birth && form.date_of_birth > today) {
            toast.error("Date of birth cannot be in the future");
            return;
        }
        if (form.anniversary_date && form.anniversary_date > today) {
            toast.error("Anniversary date cannot be in the future");
            return;
        }
        setSaving(true);
        try {
            const payload: any = {
                name: form.name.trim(),
                relationship: form.relationship,
                gender: form.gender || null,
                date_of_birth: form.date_of_birth || null,
                anniversary_date: SPOUSE_RELS.has(form.relationship) ? form.anniversary_date || null : null,
                occupation: form.occupation.trim() || null,
                is_dependent: form.is_dependent,
                notes: form.notes.trim() || null,
            };
            if (employeeId) payload.employee_id = employeeId;

            const res = await fetchWithAuth(editingId !== null ? `/api/family/${editingId}` : "/api/family", {
                method: editingId !== null ? "PUT" : "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const json = await res.json();
            if (res.ok && json.success) {
                toast.success(editingId !== null ? "Family member updated" : "Family member added");
                handleCancel();
                await fetchMembers();
            } else {
                toast.error(json.message || "Failed to save family member");
            }
        } catch {
            toast.error("An error occurred while saving family details");
        } finally {
            setSaving(false);
        }
    };

    const handleDelete = async (member: FamilyMember) => {
        if (!window.confirm(`Remove ${member.name} (${member.relationship}) from family details?`)) return;
        try {
            const res = await fetchWithAuth(`/api/family/${member.id}`, { method: "DELETE" });
            const json = await res.json();
            if (res.ok && json.success) {
                toast.success("Family member removed");
                setFamilyMembers((prev) => prev.filter((m) => m.id !== member.id));
            } else {
                toast.error(json.message || "Failed to remove");
            }
        } catch {
            toast.error("An error occurred while removing");
        }
    };

    const groups = useMemo(() => ({
        spouse: familyMembers.filter((m) => SPOUSE_RELS.has(m.relationship)),
        children: familyMembers.filter((m) => CHILD_RELS.has(m.relationship)),
        others: familyMembers.filter((m) => !SPOUSE_RELS.has(m.relationship) && !CHILD_RELS.has(m.relationship)),
    }), [familyMembers]);

    const showForm = isAddingNew || editingId !== null;
    const myBdayDays = daysUntil(dob);
    const labelCls = "text-xs font-semibold text-[#6B7280] uppercase tracking-wider";
    const inputCls = "h-11 border-[#E5E7EB] focus:border-[#2456E5] bg-white text-[#1F2937]";

    const renderGroup = (title: string, icon: React.ReactNode, items: FamilyMember[], addAs: string, emptyText: string) => (
        <section>
            <div className="flex items-center justify-between mb-3">
                <h3 className="flex items-center gap-2 text-sm font-semibold text-[#1F2937]">
                    {icon} {title}
                    <span className="text-xs font-medium text-[#6B7280] bg-[#F3F4F6] rounded-full px-2 py-0.5">{items.length}</span>
                </h3>
                {!showForm && (
                    <Button variant="ghost" size="sm" onClick={() => handleAdd(addAs)} className="h-8 text-xs text-[#2456E5] hover:bg-[#2456E5]/10">
                        <Plus className="h-3.5 w-3.5 mr-1" /> Add
                    </Button>
                )}
            </div>
            {items.length === 0 ? (
                <p className="text-xs text-[#9CA3AF] italic border border-dashed border-[#E5E7EB] rounded-xl p-4 text-center">{emptyText}</p>
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {items.map((m) => (
                        <MemberCard key={m.id} member={m} onEdit={() => handleEdit(m)} onDelete={() => handleDelete(m)} />
                    ))}
                </div>
            )}
        </section>
    );

    return (
        <div className="w-full min-w-0 space-y-6 animate-in slide-in-from-bottom-2 fade-in duration-300">
            <Card className="w-full min-w-0 bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden">
                <CardContent className="p-4 sm:p-6 md:p-8 space-y-6">
                    {/* Header */}
                    <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                        <div>
                            <h2 className="text-xl font-bold text-[#1F2937]">Family Details</h2>
                            <p className="text-sm text-[#6B7280] mt-1">
                                Marital status, spouse, children and dependents. Your birthday is shared with co-workers as a reminder, with a countdown, in the notification bell.
                            </p>
                        </div>
                        {!showForm && (
                            <Button onClick={() => handleAdd()} className="shrink-0 bg-[#2456E5] hover:bg-[#1C44C2] text-white rounded-xl font-semibold">
                                <Plus className="h-4 w-4 mr-2" /> Add Family Member
                            </Button>
                        )}
                    </div>

                    {/* Personal summary */}
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <div className="rounded-xl border border-[#E5E7EB] bg-[#F9FAFB] p-4">
                            <Label className={labelCls}>Marital Status</Label>
                            <Select value={marital || undefined} onValueChange={handleMaritalChange} disabled={!employeeId || savingMarital}>
                                <SelectTrigger className="mt-2 h-10 bg-white border-[#E5E7EB] font-medium">
                                    <SelectValue placeholder="Not specified" />
                                </SelectTrigger>
                                <SelectContent className="bg-white">
                                    {MARITAL_STATUSES.map((s) => <SelectItem key={s} value={s}>{s}</SelectItem>)}
                                </SelectContent>
                            </Select>
                        </div>
                        <div className="rounded-xl border border-[#E5E7EB] bg-[#F9FAFB] p-4">
                            <Label className={labelCls}>{employeeName ? `${employeeName}'s Birthday` : "My Birthday"}</Label>
                            <div className="mt-2 flex items-center gap-2 flex-wrap min-h-10">
                                <Cake className="h-4 w-4 text-pink-500" />
                                {dob && parseDate(dob) ? (
                                    <>
                                        <span className="text-sm font-semibold text-[#1F2937]">{formatDayMonth(dob)}</span>
                                        {myBdayDays !== null && myBdayDays <= 30 && (
                                            <Badge className="bg-pink-100 text-pink-700 border-none text-[10px] font-semibold">{countdownLabel(myBdayDays)}</Badge>
                                        )}
                                    </>
                                ) : (
                                    <span className="text-sm italic text-[#9CA3AF]">Not provided</span>
                                )}
                            </div>
                        </div>
                        <div className="rounded-xl border border-[#E5E7EB] bg-[#F9FAFB] p-4">
                            <Label className={labelCls}>Household</Label>
                            <p className="mt-2 text-sm font-semibold text-[#1F2937] min-h-10 flex items-center">
                                {groups.spouse.length} spouse · {groups.children.length} {groups.children.length === 1 ? "child" : "children"} · {groups.others.length} other
                            </p>
                        </div>
                    </div>

                    {/* Add / Edit form */}
                    {showForm && (
                        <Card className="border-[#2456E5]/30 bg-[#2456E5]/5 rounded-2xl shadow-sm">
                            <CardContent className="p-4 sm:p-6 space-y-4">
                                <div className="flex items-center justify-between">
                                    <h3 className="font-bold text-[#1F2937] text-base">
                                        {editingId !== null ? "Edit Family Member" : "Add Family Member"}
                                    </h3>
                                    <Button variant="ghost" size="sm" onClick={handleCancel} aria-label="Close" className="h-8 w-8 p-0 text-[#6B7280]">
                                        <X className="h-4 w-4" />
                                    </Button>
                                </div>

                                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                                    <div className="space-y-1.5">
                                        <Label className={labelCls}>Full Name <span className="text-[#2456E5]">*</span></Label>
                                        <Input value={form.name} maxLength={150} onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))} placeholder="Full name" className={inputCls} />
                                    </div>

                                    <div className="space-y-1.5">
                                        <Label className={labelCls}>Relationship <span className="text-[#2456E5]">*</span></Label>
                                        <Select value={form.relationship} onValueChange={handleRelationshipChange}>
                                            <SelectTrigger className={inputCls}><SelectValue placeholder="Select relationship" /></SelectTrigger>
                                            <SelectContent className="bg-white">
                                                {RELATIONSHIPS.map((r) => <SelectItem key={r} value={r}>{r}</SelectItem>)}
                                            </SelectContent>
                                        </Select>
                                    </div>

                                    <div className="space-y-1.5">
                                        <Label className={labelCls}>Gender</Label>
                                        <Select value={form.gender || undefined} onValueChange={(v) => setForm((p) => ({ ...p, gender: v }))}>
                                            <SelectTrigger className={inputCls}><SelectValue placeholder="Select gender" /></SelectTrigger>
                                            <SelectContent className="bg-white">
                                                {["Male", "Female", "Other"].map((g) => <SelectItem key={g} value={g}>{g}</SelectItem>)}
                                            </SelectContent>
                                        </Select>
                                    </div>

                                    <div className="space-y-1.5">
                                        <Label className={labelCls}>Date of Birth</Label>
                                        <Input type="date" max={new Date().toISOString().substring(0, 10)} value={form.date_of_birth} onChange={(e) => setForm((p) => ({ ...p, date_of_birth: e.target.value }))} className={inputCls} />
                                    </div>

                                    {SPOUSE_RELS.has(form.relationship) && (
                                        <div className="space-y-1.5">
                                            <Label className={labelCls}>Wedding Anniversary</Label>
                                            <Input type="date" max={new Date().toISOString().substring(0, 10)} value={form.anniversary_date} onChange={(e) => setForm((p) => ({ ...p, anniversary_date: e.target.value }))} className={inputCls} />
                                        </div>
                                    )}

                                    <div className="space-y-1.5">
                                        <Label className={labelCls}>{CHILD_RELS.has(form.relationship) ? "School / Occupation" : "Occupation"}</Label>
                                        <Input value={form.occupation} maxLength={100} onChange={(e) => setForm((p) => ({ ...p, occupation: e.target.value }))} placeholder={CHILD_RELS.has(form.relationship) ? "e.g. Grade 5, Student" : "e.g. Teacher"} className={inputCls} />
                                    </div>

                                    <div className="space-y-1.5 sm:col-span-2">
                                        <Label className={labelCls}>Notes</Label>
                                        <Input value={form.notes} maxLength={255} onChange={(e) => setForm((p) => ({ ...p, notes: e.target.value }))} placeholder="Optional" className={inputCls} />
                                    </div>

                                    <label className="sm:col-span-2 flex items-center gap-2 text-sm text-[#374151] cursor-pointer">
                                        <input type="checkbox" checked={form.is_dependent} onChange={(e) => setForm((p) => ({ ...p, is_dependent: e.target.checked }))} className="h-4 w-4 rounded border-[#D1D5DB]" />
                                        Financially dependent on me
                                    </label>
                                </div>

                                <div className="flex gap-3 pt-2 justify-end">
                                    <Button variant="outline" onClick={handleCancel} disabled={saving} className="border-[#E5E7EB] text-[#6B7280] rounded-xl font-medium">
                                        <X className="h-4 w-4 mr-2" /> Cancel
                                    </Button>
                                    <Button onClick={handleSave} disabled={saving} className="bg-[#16A34A] hover:bg-[#16A34A]/90 text-white rounded-xl font-semibold">
                                        <Save className="h-4 w-4 mr-2" />
                                        {saving ? "Saving..." : editingId !== null ? "Update Member" : "Save Member"}
                                    </Button>
                                </div>
                            </CardContent>
                        </Card>
                    )}

                    {loading ? (
                        <div className="flex items-center justify-center py-12">
                            <div className="animate-spin h-8 w-8 border-4 border-[#2456E5] border-t-transparent rounded-full" />
                        </div>
                    ) : (
                        <div className="space-y-6">
                            {renderGroup("Spouse", <Heart className="h-4 w-4 text-rose-500" />, groups.spouse, "Spouse", marital === "Married" ? "No spouse details added yet." : "Add spouse details if applicable.")}
                            {renderGroup("Children", <Baby className="h-4 w-4 text-indigo-500" />, groups.children, "Child", "No children added.")}
                            {renderGroup("Parents & Others", <Users className="h-4 w-4 text-amber-600" />, groups.others, "Father", "No other family members added.")}
                        </div>
                    )}
                </CardContent>
            </Card>
        </div>
    );
}

export default FamilyCard;
