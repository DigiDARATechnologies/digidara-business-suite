import { ReactNode } from "react";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import {
    User, Cake, Hourglass, Gauge, Mail, Phone, PhoneCall, ShieldAlert, MapPin, Home, Droplet,
    Heart, Globe2, Fingerprint, Lock, CheckCircle2, Circle,
} from "lucide-react";
import { cn } from "@/lib/utils";

interface PersonalInfoPanelProps {
    profileData: any;
    formData: any;
    isEditing: boolean;
    /** Returns true when the signed-in user may edit this field. */
    canEdit: (field: string) => boolean;
    handleChange: (name: string, value: any) => void;
}

const GENDERS = ["Male", "Female", "Other"];
const MARITAL = ["Single", "Married", "Divorced", "Widowed", "Separated"];
const BLOOD = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"];

const COMPLETENESS_FIELDS: { name: string; label: string }[] = [
    { name: "dob", label: "Date of birth" },
    { name: "gender", label: "Gender" },
    { name: "blood_group", label: "Blood group" },
    { name: "marital_status", label: "Marital status" },
    { name: "nationality", label: "Nationality" },
    { name: "personal_email", label: "Personal email" },
    { name: "phone", label: "Mobile number" },
    { name: "alt_phone", label: "Alternate mobile" },
    { name: "emergency_contact", label: "Emergency contact" },
    { name: "address_line1", label: "Street address" },
    { name: "city", label: "City" },
    { name: "state", label: "State" },
    { name: "pincode", label: "Pincode" },
];

function toDate(value?: string | null): Date | null {
    if (!value) return null;
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(value);
    if (m) return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
    const d = new Date(value);
    return isNaN(d.getTime()) ? null : d;
}

function toDateInput(value?: string | null): string {
    const d = toDate(value);
    if (!d) return "";
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function formatLong(value?: string | null): string {
    const d = toDate(value);
    return d ? d.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }) : "";
}

function ageOf(value?: string | null): number | null {
    const d = toDate(value);
    if (!d) return null;
    const now = new Date();
    let age = now.getFullYear() - d.getFullYear();
    if (now.getMonth() < d.getMonth() || (now.getMonth() === d.getMonth() && now.getDate() < d.getDate())) age--;
    return age >= 0 ? age : null;
}

function tenureOf(value?: string | null): string {
    const d = toDate(value);
    if (!d) return "—";
    const now = new Date();
    let months = (now.getFullYear() - d.getFullYear()) * 12 + (now.getMonth() - d.getMonth());
    if (now.getDate() < d.getDate()) months--;
    if (months < 0) return "Joining soon";
    const y = Math.floor(months / 12);
    const m = months % 12;
    if (y === 0 && m === 0) return "< 1 month";
    return [y ? `${y} yr${y > 1 ? "s" : ""}` : "", m ? `${m} mo` : ""].filter(Boolean).join(" ");
}

function nextBirthday(value?: string | null): { days: number; label: string } | null {
    const raw = toDate(value);
    if (!raw) return null;
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const at = (y: number) => {
        const c = new Date(y, raw.getMonth(), raw.getDate());
        return c.getMonth() !== raw.getMonth() ? new Date(y, raw.getMonth(), 28) : c;
    };
    let next = at(today.getFullYear());
    if (next < today) next = at(today.getFullYear() + 1);
    const days = Math.round((next.getTime() - today.getTime()) / 86400000);
    return { days, label: days === 0 ? "Today 🎉" : days === 1 ? "Tomorrow" : `in ${days} days` };
}

function Stat({ icon, label, value, hint, accent }: { icon: ReactNode; label: string; value: ReactNode; hint?: string; accent: string }) {
    return (
        <div className="rounded-2xl border border-[#E5E7EB] bg-white p-4 flex items-start gap-3 shadow-sm">
            <div className={cn("h-10 w-10 shrink-0 rounded-xl flex items-center justify-center", accent)}>{icon}</div>
            <div className="min-w-0">
                <p className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280]">{label}</p>
                <p className="text-lg font-bold text-[#1F2937] leading-tight [overflow-wrap:anywhere]">{value}</p>
                {hint && <p className="text-xs text-[#6B7280] mt-0.5">{hint}</p>}
            </div>
        </div>
    );
}

function Section({ icon, title, subtitle, children }: { icon: ReactNode; title: string; subtitle?: string; children: ReactNode }) {
    return (
        <section className="rounded-2xl border border-[#E5E7EB] bg-white shadow-sm overflow-hidden">
            <header className="flex items-center gap-3 px-5 py-4 border-b border-[#F3F4F6] bg-[#FAFAFB]">
                <div className="h-8 w-8 rounded-lg bg-[#2456E5]/10 text-[#2456E5] flex items-center justify-center">{icon}</div>
                <div>
                    <h3 className="text-sm font-bold text-[#1F2937]">{title}</h3>
                    {subtitle && <p className="text-xs text-[#6B7280]">{subtitle}</p>}
                </div>
            </header>
            <div className="p-5 grid grid-cols-1 sm:grid-cols-2 gap-x-8 gap-y-5">{children}</div>
        </section>
    );
}

interface FieldProps {
    label: string;
    name: string;
    icon?: ReactNode;
    value?: string | null;
    display?: string;
    type?: "text" | "date" | "select" | "tel" | "email";
    options?: string[];
    readOnly?: boolean;
    wide?: boolean;
    placeholder?: string;
    panel: PersonalInfoPanelProps;
}

function Field({ label, name, icon, value, display, type = "text", options = [], readOnly, wide, placeholder, panel }: FieldProps) {
    const { isEditing, canEdit, formData, handleChange } = panel;
    const editable = isEditing && !readOnly && canEdit(name);
    const current = formData?.[name] ?? "";
    const shown = display ?? value;

    return (
        <div className={cn("min-w-0 space-y-1.5", wide && "sm:col-span-2")}>
            <Label htmlFor={`profile-${name}`} className="text-[11px] font-semibold uppercase tracking-wider text-[#6B7280] flex items-center gap-1.5">
                {icon} {label}
                {readOnly && <Lock className="h-3 w-3 opacity-50" aria-label="Read only" />}
            </Label>
            {editable ? (
                type === "select" ? (
                    <Select value={current || undefined} onValueChange={(v) => handleChange(name, v)}>
                        <SelectTrigger id={`profile-${name}`} className="h-11 bg-white border-[#E5E7EB]">
                            <SelectValue placeholder={`Select ${label.toLowerCase()}`} />
                        </SelectTrigger>
                        <SelectContent className="bg-white">
                            {(current && !options.includes(current) ? [current, ...options] : options).map((o) => (
                                <SelectItem key={o} value={o}>{o}</SelectItem>
                            ))}
                        </SelectContent>
                    </Select>
                ) : (
                    <Input
                        id={`profile-${name}`}
                        name={name}
                        type={type}
                        placeholder={placeholder}
                        max={type === "date" ? toDateInput(new Date().toISOString()) : undefined}
                        value={type === "date" ? toDateInput(current) : current}
                        onChange={(e) => handleChange(name, e.target.value)}
                        className="h-11 bg-white border-[#E5E7EB] focus:border-[#2456E5] text-[#1F2937]"
                    />
                )
            ) : shown ? (
                <p className="text-sm font-medium text-[#1F2937] [overflow-wrap:anywhere]">{shown}</p>
            ) : (
                <p className="text-sm italic text-[#9CA3AF]">Not added yet</p>
            )}
        </div>
    );
}

export function PersonalInfoPanel(props: PersonalInfoPanelProps) {
    const { profileData: p, isEditing } = props;
    const age = ageOf(p.dob);
    const birthday = nextBirthday(p.dob);

    const missing = COMPLETENESS_FIELDS.filter((f) => !String(p[f.name] ?? "").trim());
    const done = COMPLETENESS_FIELDS.length - missing.length;
    const percent = Math.round((done / COMPLETENESS_FIELDS.length) * 100);
    const barColor = percent >= 80 ? "bg-[#16A34A]" : percent >= 50 ? "bg-[#F59E0B]" : "bg-[#EF4444]";

    const fullName = [p.first_name, p.last_name].filter(Boolean).join(" ");
    const addressLine = [p.address_line1, p.address_line2, p.city, p.state, p.pincode, p.country].filter(Boolean).join(", ");
    const F = (fp: Omit<FieldProps, "panel">) => <Field {...fp} panel={props} />;

    return (
        <div className="space-y-6 animate-in slide-in-from-bottom-2 fade-in duration-300">
            {/* At a glance */}
            <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                <Stat icon={<User className="h-5 w-5" />} accent="bg-blue-50 text-blue-600" label="Age" value={age !== null ? `${age} years` : "—"} hint={p.gender || undefined} />
                <Stat icon={<Hourglass className="h-5 w-5" />} accent="bg-emerald-50 text-emerald-600" label="Time with company" value={tenureOf(p.joining_date)} hint={p.joining_date ? `Since ${formatLong(p.joining_date)}` : undefined} />
                <Stat icon={<Cake className="h-5 w-5" />} accent="bg-pink-50 text-pink-600" label="Next birthday" value={birthday ? birthday.label : "—"} hint={p.dob ? toDate(p.dob)?.toLocaleDateString("en-GB", { day: "numeric", month: "long" }) : "Add your date of birth"} />
                <Stat icon={<Gauge className="h-5 w-5" />} accent="bg-amber-50 text-amber-600" label="Profile completeness" value={`${percent}%`} hint={`${done} of ${COMPLETENESS_FIELDS.length} details`} />
            </div>

            <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 items-start">
                {/* Main column */}
                <div className="xl:col-span-2 space-y-6 min-w-0">
                    <Section icon={<Fingerprint className="h-4 w-4" />} title="Identity" subtitle="Core personal details">
                        {F({ label: "First name", name: "first_name", value: p.first_name })}
                        {F({ label: "Last name", name: "last_name", value: p.last_name })}
                        {F({ label: "Date of birth", name: "dob", type: "date", value: p.dob, display: formatLong(p.dob), icon: <Cake className="h-3 w-3" /> })}
                        {F({ label: "Gender", name: "gender", type: "select", options: GENDERS, value: p.gender })}
                        {F({ label: "Marital status", name: "marital_status", type: "select", options: MARITAL, value: p.marital_status, icon: <Heart className="h-3 w-3" /> })}
                        {F({ label: "Blood group", name: "blood_group", type: "select", options: BLOOD, value: p.blood_group, icon: <Droplet className="h-3 w-3" /> })}
                        {F({ label: "Nationality", name: "nationality", value: p.nationality, icon: <Globe2 className="h-3 w-3" /> })}
                    </Section>

                    <Section icon={<PhoneCall className="h-4 w-4" />} title="Contact" subtitle="How we can reach you">
                        {F({ label: "Official email", name: "email", value: p.email, readOnly: true, icon: <Mail className="h-3 w-3" /> })}
                        {F({ label: "Personal email", name: "personal_email", type: "email", value: p.personal_email })}
                        {F({ label: "Mobile", name: "phone", type: "tel", value: p.phone, icon: <Phone className="h-3 w-3" /> })}
                        {F({ label: "Alternate mobile", name: "alt_phone", type: "tel", value: p.alt_phone })}
                        {F({ label: "Emergency contact", name: "emergency_contact", value: p.emergency_contact, icon: <ShieldAlert className="h-3 w-3" />, wide: true, placeholder: "Name and phone number" })}
                    </Section>

                    <Section icon={<Home className="h-4 w-4" />} title="Address" subtitle="Current residential address">
                        {F({ label: "Street address", name: "address_line1", value: p.address_line1, wide: true })}
                        {F({ label: "Area", name: "address_line2", value: p.address_line2 })}
                        {F({ label: "City", name: "city", value: p.city })}
                        {F({ label: "State", name: "state", value: p.state })}
                        {F({ label: "Pincode", name: "pincode", value: p.pincode })}
                        {F({ label: "Country", name: "country", value: p.country })}
                    </Section>
                </div>

                {/* Side column */}
                <aside className="space-y-6 min-w-0 xl:sticky xl:top-40">
                    <div className="rounded-2xl border border-[#E5E7EB] bg-white shadow-sm p-5">
                        <h3 className="text-sm font-bold text-[#1F2937]">Profile completeness</h3>
                        <div className="mt-3 h-2 rounded-full bg-[#F3F4F6] overflow-hidden" role="progressbar" aria-valuenow={percent} aria-valuemin={0} aria-valuemax={100}>
                            <div className={cn("h-full rounded-full transition-all", barColor)} style={{ width: `${percent}%` }} />
                        </div>
                        {missing.length === 0 ? (
                            <p className="mt-3 text-xs text-[#16A34A] flex items-center gap-1.5 font-medium">
                                <CheckCircle2 className="h-4 w-4" /> Your profile is complete.
                            </p>
                        ) : (
                            <>
                                <p className="mt-3 text-xs text-[#6B7280]">{isEditing ? "Fill these in to complete your profile:" : "Still missing — use Edit Profile to add:"}</p>
                                <ul className="mt-2 space-y-1.5">
                                    {missing.map((m) => (
                                        <li key={m.name} className="flex items-center gap-2 text-xs text-[#4B5563]">
                                            <Circle className="h-3 w-3 text-[#D1D5DB]" /> {m.label}
                                        </li>
                                    ))}
                                </ul>
                            </>
                        )}
                    </div>

                    <div className="rounded-2xl border border-[#E5E7EB] bg-white shadow-sm p-5 space-y-3">
                        <h3 className="text-sm font-bold text-[#1F2937]">Quick contact</h3>
                        {p.email && (
                            <a href={`mailto:${p.email}`} className="flex items-center gap-2 text-sm text-[#2456E5] hover:underline [overflow-wrap:anywhere]">
                                <Mail className="h-4 w-4 shrink-0" /> {p.email}
                            </a>
                        )}
                        {p.phone && (
                            <a href={`tel:${p.phone}`} className="flex items-center gap-2 text-sm text-[#2456E5] hover:underline">
                                <Phone className="h-4 w-4 shrink-0" /> {p.phone}
                            </a>
                        )}
                        {addressLine && (
                            <p className="flex items-start gap-2 text-xs text-[#6B7280]">
                                <MapPin className="h-4 w-4 shrink-0 mt-0.5" /> {addressLine}
                            </p>
                        )}
                        {!p.email && !p.phone && !addressLine && (
                            <p className="text-xs italic text-[#9CA3AF]">No contact details for {fullName || "this employee"} yet.</p>
                        )}
                    </div>
                </aside>
            </div>
        </div>
    );
}

export default PersonalInfoPanel;
