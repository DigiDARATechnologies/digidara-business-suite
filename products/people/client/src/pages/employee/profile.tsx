import { AuthenticatedImage } from "@/components/AuthenticatedImage";
import { useState, useEffect } from "react";
import { Layout } from "@/components/layout";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Camera, Trash2, CheckCircle2, Shield, AlertTriangle, FileText, Upload, Download, MapPin, Mail, Phone, Calendar, Briefcase, GraduationCap, Building2, X, Save } from "lucide-react";
import { cn } from "@/lib/utils";
import { useAuth } from "@/hooks/use-auth-hook";
import { toast } from "sonner";
import { differenceInMonths, format } from "date-fns";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";

const SELF_FIELDS = new Set(["first_name", "last_name", "phone", "dob", "gender", "blood_group", "marital_status", "nationality", "personal_email", "alt_phone", "emergency_contact", "address_line1", "address_line2", "city", "state", "pincode", "country", "bank_holder", "bank_name", "bank_account", "bank_ifsc", "bank_branch", "account_type"]);
const ADMIN_FIELDS = new Set([...SELF_FIELDS, ...["email", "department", "designation", "basic_salary", "hra", "allowances", "deductions", "joining_date", "employment_type", "status", "pf_deduction", "tds", "work_location", "shift", "work_days", "weekly_off", "upi_id", "username"]]);

const TABS = [
    { id: "personal", label: "👤 Personal Info" },
    { id: "job", label: "💼 Job Details" },
    { id: "salary", label: "💰 Salary Details" },
    { id: "bank", label: "🏦 Bank Details" },
    { id: "documents", label: "📂 Documents" }
];

function formatExperience(joiningDate?: string) {
    if (!joiningDate) return "Not available";
    const joined = new Date(joiningDate);
    if (Number.isNaN(joined.getTime())) return "Not available";
    const months = Math.max(0, differenceInMonths(new Date(), joined));
    const years = Math.floor(months / 12);
    const remainingMonths = months % 12;
    if (years === 0) return `${remainingMonths} ${remainingMonths === 1 ? "month" : "months"}`;
    if (remainingMonths === 0) return `${years} ${years === 1 ? "year" : "years"}`;
    return `${years} ${years === 1 ? "year" : "years"}, ${remainingMonths} ${remainingMonths === 1 ? "month" : "months"}`;
}

function formatDateDisplay(dateString?: string) {
    if (!dateString) return "—";
    const date = new Date(dateString);
    if (Number.isNaN(date.getTime())) return "—";
    return format(date, "dd MMM yyyy");
}

const Lock = ({ className }: any) => <Shield className={className} />;

// Document slots that only accept one kind of file, mirroring the server-side
// rule in backend/routes/documents.py. These slots must never be filled with an
// arbitrary picture, so the format is checked here as well as on the server.
const DOCUMENT_UPLOAD_RULES: Record<string, { accept: string; formats: string[]; description: string }> = {
    "Aadhar Card": { accept: ".pdf,application/pdf", formats: ["pdf"], description: "PDF file" },
    "PAN Card": { accept: ".pdf,application/pdf", formats: ["pdf"], description: "PDF file" },
    "Passport Photo": { accept: ".png,.jpg,.jpeg,image/png,image/jpeg", formats: ["png", "jpg", "jpeg"], description: "PNG or JPG image" },
};

const documentUploadRule = (documentName: string) => DOCUMENT_UPLOAD_RULES[documentName];

const documentFormatError = (documentName: string, file: File) => {
    const rule = documentUploadRule(documentName);
    if (!rule) return null;
    const extension = file.name.includes(".") ? file.name.split(".").pop()!.toLowerCase() : "";
    return rule.formats.includes(extension) ? null : `${documentName} must be uploaded as a ${rule.description}.`;
};

const FieldInfo = ({ label, name, value, required = false, isInput = false, type = "text", placeholder = "", readOnly = false, isEditing = false, formData = {}, handleChange = (n: string, v: any) => { } }: any) => (
    <div className="min-w-0 w-full space-y-1.5">
        <Label htmlFor={`profile-${name}`} className="max-w-full text-xs font-semibold text-[#6B7280] uppercase tracking-wider flex items-center gap-1 [overflow-wrap:anywhere]">
            {label} {required && <span className="text-[#2563EB]">*</span>}
            {readOnly && <Lock className="h-3 w-3 opacity-50" />}
        </Label>
        {isEditing && !readOnly ? (
            <Input
                id={`profile-${name}`}
                name={name}
                aria-label={label}
                type={type}
                placeholder={placeholder}
                value={(formData && (formData as any)[name]) ?? ""}
                onChange={(e) => handleChange(name, e.target.value)}
                className="min-w-0 max-w-full h-12 cursor-text text-[#1F2937] border-[#E5E7EB] focus:border-[#2563EB] focus-visible:ring-2 focus-visible:ring-[#2563EB]/30 transition-colors bg-white"
            />
        ) : isInput ? (
            <Input
                id={`profile-${name}`}
                name={name}
                aria-label={label}
                type={type}
                placeholder={placeholder}
                value={(formData && (formData as any)[name]) ?? value ?? ""}
                onChange={(e) => handleChange(name, e.target.value)}
                readOnly={readOnly}
                className={cn(
                    "min-w-0 max-w-full h-12 text-[#1F2937] border-[#E5E7EB] focus:border-[#2563EB] transition-colors",
                    readOnly ? "bg-[#F8F6F1] opacity-80 cursor-not-allowed border-transparent" : "bg-white"
                )}
            />
        ) : (
            <p className="min-w-0 max-w-full text-sm font-medium text-[#1F2937] bg-white/60 p-2.5 rounded-lg border border-[#E5E7EB] [overflow-wrap:anywhere]">{value || "—"}</p>
        )}
    </div>
);

export default function EmployeeProfile({ params }: { params?: { id?: string } }) {
    const { user: authUser, updateUser } = useAuth();
    // This route is wrapped by ProtectedRoute, so a signed-in user is guaranteed
    // here; the non-null alias keeps the extensive JSX type-safe without ?.
    const user = authUser as NonNullable<typeof authUser>;
    const [activeTab, setActiveTab] = useState("personal");
    const [isEditing, setIsEditing] = useState(false);
    const [loading, setLoading] = useState(true);
    const [payrollHistory, setPayrollHistory] = useState<any[]>([]);
    const [documents, setDocuments] = useState<any[]>([]);
    const [uploading, setUploading] = useState(false);
    const [deletingDocumentId, setDeletingDocumentId] = useState<number | null>(null);
    const [uploadingPic, setUploadingPic] = useState(false);
    const [isSaving, setIsSaving] = useState(false);
    const [profileData, setProfileData] = useState<any>(null);
    const [formData, setFormData] = useState<any>({});
    const [departments, setDepartments] = useState<any[]>([]);

    useEffect(() => {
        if (user?.id || params?.id) {
            fetchProfile();
        }
    }, [user?.id, params?.id]);

    useEffect(() => {
        fetchWithAuth("/api/departments").then(r => r.ok ? r.json() : null)
            .then(data => setDepartments(data?.data || [])).catch(() => setDepartments([]));
    }, []);

    const fetchProfile = async () => {
        try {
            const url = params?.id ? `/api/employees/${params.id}` : "/api/me/profile";
            if (!params?.id && !user?.employee_id) {
                setLoading(false);
                return;
            }
            const res = await fetchWithAuth(url);
            const json = await res.json();
            if (json.success && json.data) {
                const data = {
                    ...json.data,
                    id: json.data.id || json.data.employee_id,
                    first_name: json.data.first_name || json.data.firstName,
                    last_name: json.data.last_name || json.data.lastName,
                    employee_id: json.data.employee_id || json.data.id,
                    basic_salary: json.data.basic_salary || json.data.basicSalary || json.data.salary,
                    joining_date: json.data.joining_date || json.data.joinDate,
                    employment_type: json.data.employment_type || json.data.employmentType,
                };
                setProfileData(data);
                setFormData(data);

                // Also fetch payroll history
                const payRes = await fetchWithAuth(`/api/admin/payroll/employee/${data.id}`);
                const payJson = await payRes.json();
                if (payJson.success) {
                    setPayrollHistory(payJson.data || []);
                }

                // Also fetch documents
                const docRes = await fetchWithAuth(`/api/documents/${data.id}`);
                const docJson = await docRes.json();
                if (docJson.success) {
                    setDocuments(docJson.data || []);
                }
            } else {
                console.error("Profile fetch error:", json.message);
                toast.error(json.message || "Profile not found");
            }
        } catch (e) {
            console.error("Fetch profile failed:", e);
            toast.error("Failed to load profile");
        } finally {
            setLoading(false);
        }
    };

    const handleSave = async () => {
        if (!user || !profileData?.id || isSaving) return;

        // Department is mandatory on the employee profile: it is only editable
        // by Administrator/Admin here, so require it whenever that editor shows.
        const isAdminEditing = user.role === "Administrator" || user.role === "Admin";
        if (isAdminEditing && !String(formData.department || "").trim()) {
            toast.error("Please select a department before saving.");
            return;
        }

        const bankFields = ["bank_holder", "bank_name", "bank_account", "bank_ifsc", "bank_branch", "account_type"];
        const normalizedFormData = { ...formData };
        bankFields.forEach((field) => {
            if (typeof normalizedFormData[field] === "string") {
                normalizedFormData[field] = normalizedFormData[field].trim();
            }
        });
        if (normalizedFormData.bank_ifsc) {
            normalizedFormData.bank_ifsc = normalizedFormData.bank_ifsc.toUpperCase();
        }

        setIsSaving(true);
        try {
            const res = await fetchWithAuth(`/api/employees/${profileData.id}`, {
                method: "PUT",
                body: JSON.stringify({
                    ...Object.fromEntries(Object.entries(normalizedFormData).filter(([key]) =>
                        (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has(key)))
                })
            });
            const json = await res.json();
            if (res.ok && json.success) {
                const savedData = { ...normalizedFormData, ...(json.data || {}) };
                toast.success("Profile updated successfully");
                setProfileData(savedData);
                setFormData(savedData);

                if (user && String(savedData.id) === String(user.employee_id)) {
                    updateUser({
                        ...user,
                        name: `${savedData.first_name || ""} ${savedData.last_name || ""}`.trim(),
                        email: savedData.email
                    });
                }

                setIsEditing(false);
            } else {
                toast.error(json.message || "Update failed");
            }
        } catch (e) {
            console.error("Save profile error:", e);
            toast.error("An error occurred");
        } finally {
            setIsSaving(false);
        }
    };

    const handleCancelEdit = () => {
        setFormData({ ...profileData });
        setIsEditing(false);
    };

    const beginEditing = () => {
        const fullName = `${profileData?.first_name || ""} ${profileData?.last_name || ""}`.trim();
        setFormData({
            ...profileData,
            nationality: profileData?.nationality || "Indian",
            country: profileData?.country || "India",
            employment_type: profileData?.employment_type || "Full-time",
            work_location: profileData?.work_location || "",
            shift: profileData?.shift || "",
            work_days: profileData?.work_days || "",
            weekly_off: profileData?.weekly_off || "Sunday",
            bank_holder: profileData?.bank_holder || fullName,
            account_type: profileData?.account_type || "Savings"
        });
        setIsEditing(true);
    };

    const handleFileUpload = async (docName: string, file: File) => {
        if (!profileData?.id) return;
        const formatError = documentFormatError(docName, file);
        if (formatError) {
            toast.error(formatError);
            return;
        }
        setUploading(true);
        try {
            const formData = new FormData();
            formData.append('file', file);
            formData.append('employee_id', profileData.id.toString());
            formData.append('document_name', docName);

            const res = await fetchWithAuth('/api/documents/upload', {
                method: 'POST',
                // Note: When sending FormData, fetchingWithAuth handles headers
                body: formData
            });
            const json = await res.json();
            if (json.success) {
                toast.success(`${docName} uploaded successfully`);
                // Refresh documents list
                const docRes = await fetchWithAuth(`/api/documents/${profileData.id}`);
                const docJson = await docRes.json();
                if (docJson.success) setDocuments(docJson.data || []);
            } else {
                toast.error(json.message || "Upload failed");
            }
        } catch (err) {
            console.error(err);
            toast.error("An error occurred during upload");
        } finally {
            setUploading(false);
        }
    };

    const handleProfilePicUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const file = e.target.files?.[0];
        if (!file || !profileData?.id) return;

        setUploadingPic(true);
        try {
            const formData = new FormData();
            formData.append('file', file);

            const res = await fetchWithAuth(`/api/employees/${profileData.id}/profile-picture`, {
                method: 'POST',
                body: formData
            });
            const json = await res.json();
            if (json.success) {
                toast.success("Profile picture updated");
                setProfileData({ ...profileData, profile_picture: json.filename });
                if (user && profileData.id === user.employee_id) {
                    updateUser({ ...user, profile_picture: json.filename });
                }
            } else {
                toast.error(json.message || "Failed to upload picture");
            }
        } catch (err) {
            console.error(err);
            toast.error("An error occurred");
        } finally {
            setUploadingPic(false);
        }
    };

    const handleDeleteProfilePic = async () => {
        if (!profileData?.id) return;
        if (!window.confirm("Remove your profile picture?")) return;

        setUploadingPic(true);
        try {
            const res = await fetchWithAuth(`/api/employees/${profileData.id}/profile-picture`, {
                method: 'DELETE'
            });
            const json = await res.json();
            if (json.success) {
                toast.success("Profile picture removed");
                setProfileData({ ...profileData, profile_picture: null });
                if (user && profileData.id === user.employee_id) {
                    updateUser({ ...user, profile_picture: undefined });
                }
            } else {
                toast.error(json.message || "Failed to remove picture");
            }
        } catch (err) {
            console.error(err);
            toast.error("An error occurred");
        } finally {
            setUploadingPic(false);
        }
    };

    const handleViewDocument = async (documentId: number) => {
        try {
            const response = await fetchWithAuth(`/api/documents/document/${documentId}/download`);
            if (!response.ok) throw new Error("Document download was denied");
            const objectUrl = URL.createObjectURL(await response.blob());
            window.open(objectUrl, '_blank', 'noopener,noreferrer');
            window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
        } catch (error) {
            console.error(error);
            toast.error("Unable to open this document");
        }
    };

    const handleDeleteDocument = async (document: any) => {
        if (!document?.id || deletingDocumentId !== null) return;
        if (!window.confirm(`Delete the uploaded ${document.document_name}?`)) return;

        setDeletingDocumentId(document.id);
        try {
            const res = await fetchWithAuth(`/api/documents/document/${document.id}`, {
                method: 'DELETE'
            });
            const json = await res.json();

            if (res.ok && json.success) {
                setDocuments((current) => current.filter((item) => item.id !== document.id));
                toast.success(`${document.document_name} deleted successfully`);
            } else {
                toast.error(json.message || "Failed to delete document");
            }
        } catch (err) {
            console.error(err);
            toast.error("An error occurred while deleting the document");
        } finally {
            setDeletingDocumentId(null);
        }
    };

    const handleUpdatePassword = async () => {
        if (!user?.email) return;
        if (!formData.current_password || !formData.new_password || !formData.confirm_password) {
            toast.error("Please fill all password fields");
            return;
        }
        if (formData.new_password !== formData.confirm_password) {
            toast.error("New passwords do not match");
            return;
        }

        try {
            const res = await fetchWithAuth("/api/employees/update-password", {
                method: "POST",
                body: JSON.stringify({
                    email: user.email,
                    current_password: formData.current_password,
                    new_password: formData.new_password
                })
            });
            const json = await res.json();
            if (json.success) {
                toast.success("Password updated successfully");
                setFormData((prev: any) => ({
                    ...prev,
                    current_password: "",
                    new_password: "",
                    confirm_password: ""
                }));
            } else {
                toast.error(json.message || "Password update failed");
            }
        } catch (e) {
            console.error("Update password error:", e);
            toast.error("An error occurred during password update");
        }
    };

    const handleChange = (name: string, value: any) => {
        setFormData((prev: any) => ({ ...prev, [name]: value }));
    };

    const getInitials = () => {
        if (!profileData) return "U";
        const f = profileData.first_name?.charAt(0) || "";
        const l = profileData.last_name?.charAt(0) || "";
        return (f + l).toUpperCase() || "U";
    };

    if (loading) {
        return (
            <Layout>
                <div className="flex h-[80vh] items-center justify-center flex-col gap-4">
                    <div className="animate-spin h-10 w-10 border-4 border-[#3B82F6] border-t-transparent rounded-full"></div>
                    {!user && <p className="text-[#6B7280]">Please log in to view your profile.</p>}
                </div>
            </Layout>
        );
    }

    if (!profileData) {
        return (
            <Layout>
                <div className="flex h-[80vh] items-center justify-center flex-col gap-4 text-center">
                    <AlertTriangle className="h-12 w-12 text-[#F59E0B] mb-2" />
                    <h2 className="text-2xl font-bold text-[#1F2937]">Profile Not Found</h2>
                    <p className="text-[#6B7280] max-w-md mx-auto">
                        We couldn't find an employee record associated with your account ({user?.email}).
                        This could mean:
                    </p>
                    <ul className="text-left text-[#6B7280] text-sm max-w-md mx-auto space-y-2">
                        <li>• Your employee profile hasn't been created yet</li>
                        <li>• There's a mismatch between your login email and employee record</li>
                        <li>• The employee record was deleted or is inactive</li>
                    </ul>
                    <p className="text-[#6B7280] max-w-md mx-auto mt-4">
                        Please contact HR or your administrator to ensure your profile is set up correctly.
                    </p>
                    <div className="flex gap-4 mt-6">
                        <Button onClick={() => fetchProfile()} variant="outline" className="border-[#E5E7EB] text-[#1F2937] hover:bg-white">Retry</Button>
                        <Button onClick={() => window.location.href = '/employee/dashboard'} className="bg-[#3B82F6] text-white hover:bg-[#2563EB]">Back to Dashboard</Button>
                    </div>
                </div>
            </Layout>
        );
    }

    return (
        <Layout>
            <div className="min-w-0 max-w-6xl mx-auto space-y-6 pb-16 animate-in fade-in duration-500">

                {/* Header */}
                <div className="flex min-w-0 flex-col gap-6 md:flex-row md:justify-between md:items-center bg-white p-4 sm:p-6 rounded-2xl border border-[#E5E7EB] shadow-lg relative overflow-hidden">
                    <div className="absolute top-0 right-0 w-[300px] h-[300px] bg-[#2563EB]/10 rounded-full blur-[80px] -z-10 pointer-events-none"></div>
                    <div className="min-w-0">
                        <h1 className="text-2xl sm:text-3xl font-display font-bold text-[#1F2937] tracking-tight break-words">
                            {params?.id ? `${profileData?.first_name || ''} ${profileData?.last_name || ''}`.trim() || 'Employee Profile' : 'My Profile'}
                        </h1>
                        <p className="text-[#6B7280] mt-1 text-sm">
                            {params?.id ? `View and manage ${profileData?.first_name || ''} ${profileData?.last_name || ''}`.trim() + "'s information" : 'View and manage your personal information'}
                        </p>
                    </div>
                    <div className="flex w-full flex-col gap-3 sm:w-auto sm:flex-row md:shrink-0">
                        {isEditing ? (
                            <>
                                <Button onClick={handleCancelEdit} disabled={isSaving} variant="outline" className="w-full sm:w-auto border-[#E5E7EB] text-[#6B7280] hover:text-[#1F2937] hover:bg-white rounded-xl transition-all">
                                    <X className="w-4 h-4 mr-2" /> Cancel
                                </Button>
                                <Button onClick={handleSave} disabled={isSaving} className="w-full sm:w-auto bg-[#16A34A] hover:bg-[#16A34A]/90 text-white rounded-xl shadow-[0_0_15px_rgba(22,163,74,0.2)] transition-all">
                                    <Save className="w-4 h-4 mr-2" /> Save Changes
                                </Button>
                            </>
                        ) : (
                            <Button onClick={beginEditing} className="w-full sm:w-auto bg-[#2563EB] hover:bg-[#1D4ED8] text-white rounded-xl shadow-[0_0_15px_rgba(37,99,235,0.2)] hover:shadow-[0_0_20px_rgba(37,99,235,0.3)] transition-all">
                                Edit Profile
                            </Button>
                        )}
                    </div>
                </div>

                {/* Profile Header Card */}
                <Card className="w-full min-w-0 bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden relative">
                    <div className="absolute top-0 left-0 w-1/3 h-full bg-gradient-to-r from-[#2563EB]/10 to-transparent pointer-events-none mix-blend-overlay"></div>
                    <CardContent className="min-w-0 p-4 sm:p-6 md:p-8 flex flex-col lg:flex-row gap-6 lg:gap-8 items-center lg:items-start relative z-10">

                        <div className="flex flex-col items-center shrink-0 gap-4 mt-2">
                            <div className="w-28 h-28 md:w-32 md:h-32 rounded-full bg-gradient-to-br from-[#2563EB] to-[#1D4ED8] flex items-center justify-center text-4xl font-bold text-white shadow-[0_0_30px_rgba(37,99,235,0.2)] border-4 border-white ring-2 ring-[#E2E8F0] overflow-hidden">
                                {profileData?.profile_picture ? (
                                    <AuthenticatedImage
                                        src={`/api/employees/profile-pictures/${profileData.profile_picture}`}
                                        alt="Profile"
                                        className="w-full h-full object-cover"
                                        onError={(e) => { e.currentTarget.style.display = 'none'; e.currentTarget.parentElement?.append(getInitials()); }}
                                    />
                                ) : getInitials()}
                            </div>

                            <div className="flex items-center justify-center gap-4 w-full">
                                <input
                                    type="file"
                                    id="profile-pic-upload"
                                    className="hidden"
                                    accept="image/*"
                                    onChange={handleProfilePicUpload}
                                    disabled={uploadingPic}
                                />
                                <label
                                    htmlFor="profile-pic-upload"
                                    className={cn(
                                        "text-[10px] font-black uppercase tracking-wider text-[#2563EB] hover:text-[#1D4ED8] hover:underline cursor-pointer transition-colors",
                                        uploadingPic && "opacity-50 cursor-not-allowed"
                                    )}
                                >
                                    {profileData?.profile_picture ? "Change Photo" : "Add Photo"}
                                </label>

                                {profileData?.profile_picture && (
                                    <button
                                        onClick={handleDeleteProfilePic}
                                        disabled={uploadingPic}
                                        className={cn(
                                            "text-[10px] font-black uppercase tracking-wider text-[#EF4444] hover:text-[#DC2626] hover:underline cursor-pointer transition-colors",
                                            uploadingPic && "opacity-50 cursor-not-allowed"
                                        )}
                                    >
                                        Remove
                                    </button>
                                )}
                            </div>
                        </div>

                        <div className="min-w-0 flex-1 w-full flex flex-col items-center lg:items-start text-center lg:text-left">
                            <div className="flex min-w-0 max-w-full flex-col lg:flex-row gap-3 items-center lg:items-start mb-2">
                                <h2 className="max-w-full text-2xl font-bold text-[#1F2937] tracking-tight [overflow-wrap:anywhere]">{profileData.first_name} {profileData.last_name}</h2>
                                <Badge variant="outline" className="border-[#E5E7EB] bg-white/50 text-[#6B7280] font-medium tracking-wide">EMP{profileData.employee_number ?? profileData.id}</Badge>
                            </div>
                            <p className="max-w-full text-[#2563EB] font-medium text-sm lg:text-base mb-6 [overflow-wrap:anywhere]">{profileData.designation}</p>

                            <div className="grid min-w-0 grid-cols-1 sm:grid-cols-3 gap-4 w-full">
                                <div className="h-full min-h-24 min-w-0 space-y-1 text-center lg:text-left bg-white/40 p-3 rounded-xl border border-[#16A34A]/20 overflow-hidden relative flex flex-col justify-center">
                                    <div className="absolute top-0 right-0 w-8 h-8 bg-[#16A34A]/10 rounded-bl-3xl"></div>
                                    <p className="text-[11px] uppercase tracking-wider text-[#6B7280] font-semibold">Status</p>
                                    <p className="min-w-0 text-sm text-[#16A34A] font-semibold flex items-center justify-center lg:justify-start gap-1.5 [overflow-wrap:anywhere]"><span className="h-2 w-2 shrink-0 rounded-full bg-[#16A34A] animate-pulse"></span> {profileData.status}</p>
                                </div>
                                <div className="h-full min-h-24 min-w-0 space-y-1 text-center lg:text-left bg-white/40 p-3 rounded-xl border border-[#E5E7EB] flex flex-col justify-center">
                                    <p className="text-[11px] uppercase tracking-wider text-[#6B7280] font-semibold">Joined Date</p>
                                    <p className="min-w-0 text-sm text-[#1F2937] font-medium flex items-center justify-center lg:justify-start gap-1.5 [overflow-wrap:anywhere]"><Calendar className="h-3.5 w-3.5 shrink-0 opacity-70" /> {formatDateDisplay(profileData.joining_date)}</p>
                                </div>
                                <div className="h-full min-h-24 min-w-0 space-y-1 text-center lg:text-left bg-white/40 p-3 rounded-xl border border-[#E5E7EB] flex flex-col justify-center">
                                    <p className="text-[11px] uppercase tracking-wider text-[#6B7280] font-semibold">Experience</p>
                                    <p className="min-w-0 text-sm text-[#1F2937] font-medium flex items-center justify-center lg:justify-start gap-1.5 [overflow-wrap:anywhere]"><Briefcase className="h-3.5 w-3.5 shrink-0 opacity-70" /> {formatExperience(profileData.joining_date)}</p>
                                </div>
                            </div>
                        </div>
                    </CardContent>
                </Card>

                {/* Profile Tabs */}
                <div className="flex overflow-x-auto custom-scrollbar gap-2 sticky top-[80px] z-20 bg-[#F8F6F1]/90 backdrop-blur-md py-4 border-b border-[#E5E7EB] -mx-4 px-4 md:mx-0 md:px-0">
                    {TABS.map(tab => (
                        <Button
                            key={tab.id}
                            onClick={() => setActiveTab(tab.id)}
                            variant={activeTab === tab.id ? "default" : "outline"}
                            className={cn(
                                "rounded-full px-5 py-2 whitespace-nowrap text-sm font-semibold transition-all border shrink-0",
                                activeTab === tab.id
                                    ? "bg-[#2563EB]/10 text-[#2563EB] border-[#2563EB]/30 hover:bg-[#2563EB]/20 shadow-[0_0_10px_rgba(37,99,235,0.05)]"
                                    : "bg-white text-[#6B7280] hover:text-[#1F2937] border-[#E5E7EB] hover:bg-white/50 hover:border-[#E5E7EB]"
                            )}
                        >
                            {tab.label}
                        </Button>
                    ))}
                </div>

                {/* Tab Content Area */}
                <div className="mt-6 min-w-0 w-full">
                    {activeTab !== "salary" && activeTab !== "documents" && (
                        <div className="mb-4 flex w-full flex-wrap items-center justify-end gap-3 rounded-xl border border-[#E5E7EB] bg-white p-3 shadow-sm">
                            {isEditing ? (
                                <>
                                    <Button onClick={handleCancelEdit} disabled={isSaving} variant="outline" className="min-w-[120px] border-[#E5E7EB] text-[#6B7280] hover:text-[#1F2937]">
                                        <X className="mr-2 h-4 w-4" /> Cancel
                                    </Button>
                                    <Button onClick={handleSave} disabled={isSaving} className="min-w-[150px] bg-[#16A34A] text-white hover:bg-[#16A34A]/90">
                                        <Save className="mr-2 h-4 w-4" /> Save Changes
                                    </Button>
                                </>
                            ) : (
                                <Button onClick={beginEditing} className="min-w-[150px] bg-[#2563EB] text-white hover:bg-[#1D4ED8]">
                                    Edit Profile
                                </Button>
                            )}
                        </div>
                    )}

                    {/* TAB 1: PERSONAL INFO */}
                    {activeTab === "personal" && (
                        <Card className="w-full min-w-0 bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden animate-in slide-in-from-bottom-2 fade-in duration-300">
                            <CardContent className="min-w-0 p-4 sm:p-6 md:p-8 space-y-8">
                                <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-x-8 gap-y-6">
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("first_name")} formData={formData} handleChange={handleChange} label="First Name" name="first_name" value={profileData.first_name} />
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("last_name")} formData={formData} handleChange={handleChange} label="Last Name" name="last_name" value={profileData.last_name} />

                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("dob")} formData={formData} handleChange={handleChange} label="Date of Birth" name="dob" value={profileData.dob || "Not provided"} />
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("gender")} formData={formData} handleChange={handleChange} label="Gender" name="gender" value={profileData.gender || "Not specified"} />

                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("blood_group")} formData={formData} handleChange={handleChange} label="Blood Group" name="blood_group" value={profileData.blood_group || "Not provided"} />
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("marital_status")} formData={formData} handleChange={handleChange} label="Marital Status" name="marital_status" value={profileData.marital_status || "Not specified"} />

                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("nationality")} formData={formData} handleChange={handleChange} label="Nationality" name="nationality" value={profileData.nationality || "Indian"} />
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("personal_email")} formData={formData} handleChange={handleChange} label="Personal Email" name="personal_email" value={profileData.personal_email || "Not provided"} />

                                    <div className="col-span-1 lg:col-span-2 grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-x-8 gap-y-6 pt-4 border-t border-[#E5E7EB] w-full">
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("email")} formData={formData} handleChange={handleChange} label="Official Email" name="email" value={profileData.email} readOnly />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("phone")} formData={formData} handleChange={handleChange} label="Mobile" name="phone" value={profileData.phone || "Not provided"} />

                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("alt_phone")} formData={formData} handleChange={handleChange} label="Alternate Mobile" name="alt_phone" value={profileData.alt_phone || "Not provided"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("emergency_contact")} formData={formData} handleChange={handleChange} label="Emergency Contact" name="emergency_contact" value={profileData.emergency_contact || "Not provided"} />
                                    </div>
                                </div>

                                <div className="pt-6 border-t border-[#E5E7EB] space-y-6">
                                    <h3 className="text-sm font-bold text-[#2563EB] uppercase tracking-widest flex items-center gap-2"><MapPin className="h-4 w-4" /> Address Details</h3>
                                    <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-x-8 gap-y-6">
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("address_line1")} formData={formData} handleChange={handleChange} label="Street Address" name="address_line1" value={profileData.address_line1 || "Not provided"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("address_line2")} formData={formData} handleChange={handleChange} label="Area" name="address_line2" value={profileData.address_line2 || "Not provided"} />

                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("city")} formData={formData} handleChange={handleChange} label="City" name="city" value={profileData.city || "Not provided"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("state")} formData={formData} handleChange={handleChange} label="State" name="state" value={profileData.state || "Not provided"} />

                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("pincode")} formData={formData} handleChange={handleChange} label="Pincode" name="pincode" value={profileData.pincode || "Not provided"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("country")} formData={formData} handleChange={handleChange} label="Country" name="country" value={profileData.country || "India"} />
                                    </div>
                                </div>
                            </CardContent>
                        </Card>
                    )}

                    {/* TAB 2: JOB DETAILS */}
                    {activeTab === "job" && (
                        <Card className="w-full min-w-0 bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden animate-in slide-in-from-bottom-2 fade-in duration-300 relative">
                            <CardContent className="min-w-0 p-4 sm:p-6 md:p-8 space-y-8">
                                <div className="flex justify-end">
                                    <div className="bg-white/50 border border-[#E5E7EB] rounded-lg p-2 flex items-center gap-2 text-xs text-[#2563EB]">
                                        <Shield className="h-3.5 w-3.5 text-[#2563EB] shrink-0" /> <span className="hidden sm:inline">You can now update your Job Details. All changes will be saved for HR.</span><span className="sm:hidden">HR Updated</span>
                                    </div>
                                </div>
                                <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-x-8 gap-y-6">
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("id")} formData={formData} handleChange={handleChange} label="Employee ID" name="id" value={`EMP${profileData.employee_number ?? profileData.id}`} readOnly />

                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("designation")} formData={formData} handleChange={handleChange} label="Designation" name="designation" value={profileData.designation || "Not specified"} />
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("employment_type")} formData={formData} handleChange={handleChange} label="Employment Type" name="employment_type" value={profileData.employment_type || "Full-time"} />

                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("joining_date")} formData={formData} handleChange={handleChange} label="Date of Joining" name="joining_date" value={formatDateDisplay(profileData.joining_date)} />
                                    <div className="min-w-0 w-full space-y-1.5">
                                        <Label className="text-xs font-semibold text-[#6B7280] uppercase tracking-wider">Department <span className="text-red-500">*</span></Label>
                                        {isEditing && (user.role === "Administrator" || user.role === "Admin") ? <Select value={formData.department || ""} onValueChange={value => handleChange("department", value)}><SelectTrigger className="h-12 bg-white"><SelectValue placeholder="Select active department" /></SelectTrigger><SelectContent>{departments.map(department => <SelectItem key={department.id} value={department.name}>{department.name}</SelectItem>)}</SelectContent></Select> : <p className="min-w-0 max-w-full text-sm font-medium text-[#1F2937] bg-white/60 p-2.5 rounded-lg border border-[#E5E7EB]">{profileData.department || "Not specified"}</p>}
                                    </div>

                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("role")} formData={formData} handleChange={handleChange} label="Role" name="role" value={profileData.role || profileData.designation || "Employee"} readOnly />
                                    <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("status")} formData={formData} handleChange={handleChange} label="Status" name="status" value={profileData.status || "Active"} />

                                    <div className="space-y-1.5 w-full">
                                        <Label className="text-xs font-semibold text-[#6B7280] uppercase tracking-wider flex items-center gap-1">Confirmation Status <Lock className="h-3 w-3 opacity-50" /></Label>
                                        <div className="flex items-center gap-2 bg-white/60 p-2.5 rounded-lg border border-[#E5E7EB] text-sm font-medium">
                                            <CheckCircle2 className="h-4 w-4 text-[#16A34A]" /> <span className="text-[#16A34A]">Confirmed</span>
                                        </div>
                                    </div>
                                    <FieldInfo label="Reporting Manager" value="— (Top Level)" readOnly />

                                    <div className="col-span-1 lg:col-span-2 pt-4 border-t border-[#E5E7EB] grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-x-8 gap-y-6">
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("work_location")} formData={formData} handleChange={handleChange} label="Work Location" name="work_location" value={profileData.work_location || "—"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("shift")} formData={formData} handleChange={handleChange} label="Shift" name="shift" value={profileData.shift || "—"} />

                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("work_days")} formData={formData} handleChange={handleChange} label="Work Days" name="work_days" value={profileData.work_days || "—"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("weekly_off")} formData={formData} handleChange={handleChange} label="Weekly Off" name="weekly_off" value={profileData.weekly_off || "Sunday"} />
                                    </div>
                                </div>
                            </CardContent>
                        </Card>
                    )}

                    {/* TAB 3: SALARY DETAILS */}
                    {activeTab === "salary" && (
                        <div className="min-w-0 w-full space-y-6 animate-in slide-in-from-bottom-2 fade-in duration-300">
                            <Card className="w-full min-w-0 bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden relative">
                                <div className="absolute top-4 right-4 bg-white/50 border border-[#E5E7EB] rounded-lg p-2 flex items-center gap-2 text-xs text-[#6B7280]">
                                    <Lock className="h-3.5 w-3.5 text-[#6B7280]" /> <span className="hidden md:inline">Salary details are read-only. Contact HR for queries.</span>
                                </div>

                                <div className="min-w-0 p-4 pr-16 sm:p-6 sm:pr-16 md:p-8 md:pr-16 border-b border-[#E5E7EB]">
                                    <h2 className="text-xl font-bold text-[#1F2937] mb-2">Salary Configuration</h2>
                                    <p className="text-[#6B7280] text-sm">Your standard compensation structure as managed by HR.</p>
                                </div>

                                <CardContent className="employee-profile-salary-grid min-w-0 p-4 pt-6 sm:p-6 md:p-8 grid grid-cols-1 xl:grid-cols-2 gap-6 xl:gap-12">
                                    {/* Use latest payroll data if available, otherwise fallback to profile configuration */}
                                    {(() => {
                                        const latest = payrollHistory[0] || {};
                                        const basic = Number(latest.basic_salary || profileData.basic_salary || 0);
                                        const hra = Number(latest.hra || profileData.hra || 0);
                                        const allowances = Number(latest.allowances || profileData.allowances || 0);
                                        const pf = Number(latest.pf_deduction || profileData.pf_deduction || 0);
                                        const tds = Number(latest.tds || profileData.tds || 0);
                                        const deductions = Number(latest.deductions || 0);
                                        const gross = basic + hra + allowances;
                                        const totalDeductions = pf + tds + deductions;
                                        const net = Number(latest.net_salary || (gross - totalDeductions) || 0);

                                        return (
                                            <>
                                                <div className="min-w-0 space-y-6">
                                                    <div className="h-full min-w-0 bg-white/50 border border-[#E5E7EB] rounded-xl p-4 sm:p-5 relative overflow-hidden">
                                                        <div className="absolute top-0 right-0 w-16 h-16 bg-[#2563EB]/5 rounded-bl-full"></div>
                                                        <h3 className="text-sm font-bold text-[#6B7280] uppercase tracking-widest mb-4 border-b border-[#E5E7EB] pb-2">Earnings</h3>
                                                        <div className="space-y-3 text-sm">
                                                            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-baseline gap-4"><span className="min-w-0 text-[#1F2937] [overflow-wrap:anywhere]">Basic Pay</span><span className="whitespace-nowrap text-right font-semibold text-[#1F2937]">₹ {basic.toLocaleString()}</span></div>
                                                            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-baseline gap-4"><span className="min-w-0 text-[#1F2937] [overflow-wrap:anywhere]">HRA</span><span className="whitespace-nowrap text-right font-semibold text-[#1F2937]">₹ {hra.toLocaleString()}</span></div>
                                                            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-baseline gap-4"><span className="min-w-0 text-[#1F2937] [overflow-wrap:anywhere]">{latest.allowance_type || "Allowances"}</span><span className="whitespace-nowrap text-right font-semibold text-[#1F2937]">₹ {allowances.toLocaleString()}</span></div>
                                                            {allowances > 0 && latest.allowance_reason && (
                                                                <p className="rounded-lg bg-blue-50 px-3 py-2 text-xs font-medium text-blue-700">
                                                                    Admin reason: {latest.allowance_reason}
                                                                </p>
                                                            )}
                                                        </div>
                                                        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-baseline gap-4 pt-3 mt-3 border-t border-[#E5E7EB] font-bold text-base">
                                                            <span className="min-w-0 text-[#1F2937] [overflow-wrap:anywhere]">Gross Pay</span><span className="whitespace-nowrap text-right text-[#2563EB]">₹ {gross.toLocaleString()}</span>
                                                        </div>
                                                    </div>

                                                    <div className="h-full min-w-0 bg-white/50 border border-[#E5E7EB] rounded-xl p-4 sm:p-5 relative overflow-hidden">
                                                        <div className="absolute top-0 right-0 w-16 h-16 bg-[#DC2626]/5 rounded-bl-full"></div>
                                                        <h3 className="text-sm font-bold text-[#6B7280] uppercase tracking-widest mb-4 border-b border-[#E5E7EB] pb-2">Deductions</h3>
                                                        <div className="space-y-3 text-sm">
                                                            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-baseline gap-4"><span className="min-w-0 text-[#1F2937] [overflow-wrap:anywhere]">PF Deduction</span><span className="whitespace-nowrap text-right font-semibold text-[#DC2626]">-₹ {pf.toLocaleString()}</span></div>
                                                            <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-baseline gap-4"><span className="min-w-0 text-[#1F2937] [overflow-wrap:anywhere]">TDS</span><span className="whitespace-nowrap text-right font-semibold text-[#DC2626]">-₹ {tds.toLocaleString()}</span></div>
                                                        </div>
                                                        <div className="grid min-w-0 grid-cols-[minmax(0,1fr)_auto] items-baseline gap-4 pt-3 mt-3 border-t border-[#E5E7EB] font-bold text-base">
                                                            <span className="min-w-0 text-[#1F2937] [overflow-wrap:anywhere]">Total Deductions</span><span className="whitespace-nowrap text-right text-[#DC2626]">₹ {totalDeductions.toLocaleString()}</span>
                                                        </div>
                                                    </div>
                                                </div>

                                                <div className="min-w-0 space-y-6 flex flex-col justify-between">
                                                    <div className="min-w-0 bg-gradient-to-br from-[#2563EB]/10 to-[#1D4ED8]/5 border border-[#2563EB]/20 rounded-2xl p-5 sm:p-8 flex flex-col items-center justify-center text-center shadow-[0_0_40px_rgba(37,99,235,0.05)] relative overflow-hidden">
                                                        <Label className="text-sm font-bold text-[#2563EB] uppercase mb-4 tracking-wider z-10">Net Monthly Home</Label>
                                                        <h2 className="max-w-full text-3xl sm:text-4xl xl:text-5xl font-black text-[#1F2937] tracking-tight leading-none mb-3 z-10 [overflow-wrap:anywhere]">₹ {net.toLocaleString()}</h2>
                                                        <p className="text-sm text-[#6B7280] z-10">{latest.month ? `(${format(new Date(latest.month + '-01'), "MMMM yyyy")})` : "(Standard Estimate)"}</p>
                                                        <Button
                                                            onClick={() => window.location.href = '/employee/reports'}
                                                            className="mt-6 bg-[#2563EB] text-white hover:bg-[#1D4ED8] rounded-xl px-8 shadow-lg z-10 font-semibold tracking-wide"
                                                        >
                                                            <FileText className="h-4 w-4 mr-2" /> View Recent Payslips
                                                        </Button>
                                                    </div>

                                                    <div className="min-w-0 bg-white/50 border border-[#E5E7EB] rounded-xl p-4 sm:p-5">
                                                        <h3 className="text-sm font-bold text-[#6B7280] uppercase tracking-widest mb-4 border-b border-[#E5E7EB] pb-2">Annual Summary</h3>
                                                        <div className="grid min-w-0 grid-cols-1 md:grid-cols-3 gap-4 divide-y md:divide-y-0 md:divide-x divide-[#E2E8F0]">
                                                            <div className="min-w-0 text-center md:pr-4">
                                                                <p className="text-[11px] text-[#6B7280] uppercase tracking-wider font-semibold mb-1">Gross Annual</p>
                                                                <p className="max-w-full text-lg font-bold text-[#1F2937] [overflow-wrap:anywhere]">₹ {(gross * 12).toLocaleString()}</p>
                                                            </div>
                                                            <div className="min-w-0 text-center md:px-4 pt-3 md:pt-0">
                                                                <p className="text-[11px] text-[#6B7280] uppercase tracking-wider font-semibold mb-1">Net Annual</p>
                                                                <p className="max-w-full text-lg font-bold text-[#1F2937] [overflow-wrap:anywhere]">₹ {(net * 12).toLocaleString()}</p>
                                                            </div>
                                                            <div className="min-w-0 text-center md:pl-4 pt-3 md:pt-0">
                                                                <p className="text-[11px] text-[#6B7280] uppercase tracking-wider font-semibold mb-1">CTC</p>
                                                                <p className="max-w-full text-lg font-bold text-[#16A34A] [overflow-wrap:anywhere]">₹ {(gross * 12).toLocaleString()}</p>
                                                            </div>
                                                        </div>
                                                    </div>
                                                </div>
                                            </>
                                        );
                                    })()}
                                </CardContent>

                                {/* Payslip History Table */}
                                <div id="recent-payslips-anchor" className="employee-profile-payslips min-w-0 border-t border-[#E5E7EB] p-4 sm:p-6 md:p-8">
                                    <div className="flex flex-wrap items-center justify-between gap-3 mb-6">
                                        <h3 className="text-lg font-bold text-[#1F2937]">Recent Payslips</h3>
                                        <Badge variant="outline" className="bg-[#2563EB]/5 text-[#2563EB] border-[#2563EB]/20">{payrollHistory.length} Records</Badge>
                                    </div>

                                    <div className="overflow-x-auto">
                                        <table className="w-full text-left border-collapse">
                                            <thead>
                                                <tr className="border-b border-[#E5E7EB] text-xs font-bold uppercase tracking-wider text-[#6B7280]">
                                                    <th className="py-4 px-4">Month</th>
                                                    <th className="py-4 px-4">Gross Salary</th>
                                                    <th className="py-4 px-4">Allowances</th>
                                                    <th className="py-4 px-4">Deductions</th>
                                                    <th className="py-4 px-4 text-emerald-600">Net Paid</th>
                                                    <th className="py-4 px-4">Status</th>
                                                    <th className="py-4 px-4 text-right">Action</th>
                                                </tr>
                                            </thead>
                                            <tbody className="divide-y divide-[#F3F4F6]">
                                                {payrollHistory.length > 0 ? payrollHistory.map((item, idx) => (
                                                    <tr key={idx} className="hover:bg-[#F9FAFB] transition-colors group">
                                                        <td className="py-4 px-4 font-semibold text-[#1F2937]">{item.month}</td>
                                                        <td className="py-4 px-4 text-sm text-[#374151]">
                                                            ₹ {(Number(item.basic_salary || 0) + Number(item.hra || 0) + Number(item.allowances || 0)).toLocaleString()}
                                                        </td>
                                                        <td className="py-4 px-4 text-sm font-semibold text-[#2563EB]">
                                                            <p>₹ {Number(item.allowances || 0).toLocaleString()}</p>
                                                            {Number(item.allowances || 0) > 0 && item.allowance_type && (
                                                                <p className="mt-1 text-[10px] font-bold uppercase tracking-wide text-blue-700">{item.allowance_type}</p>
                                                            )}
                                                            {Number(item.allowances || 0) > 0 && item.allowance_reason && (
                                                                <p className="mt-1 max-w-56 text-xs font-medium text-[#6B7280]" title={item.allowance_reason}>
                                                                    {item.allowance_reason}
                                                                </p>
                                                            )}
                                                        </td>
                                                        <td className="py-4 px-4 text-sm text-[#DC2626] font-medium">-₹ {Number(item.deductions).toLocaleString()}</td>
                                                        <td className="py-4 px-4 text-sm text-[#059669] font-bold">₹ {Number(item.net_salary).toLocaleString()}</td>
                                                        <td className="py-4 px-4">
                                                            <Badge className={cn(
                                                                "text-[10px] uppercase font-bold px-2 py-0.5 shadow-none",
                                                                item.status === 'Paid' ? "bg-emerald-100 text-emerald-700 hover:bg-emerald-100" : "bg-amber-100 text-amber-700 hover:bg-amber-100"
                                                            )}>
                                                                {item.status}
                                                            </Badge>
                                                        </td>
                                                        <td className="py-4 px-4 text-right">
                                                            <Button
                                                                variant="ghost"
                                                                size="sm"
                                                                onClick={() => window.location.href = `/employee/reports?month=${item.month}`}
                                                                className="h-8 text-[#2563EB] hover:bg-[#2563EB]/10 font-bold"
                                                            >
                                                                <Download className="h-3.5 w-3.5 mr-1" /> PDF
                                                            </Button>
                                                        </td>
                                                    </tr>
                                                )) : (
                                                    <tr>
                                                        <td colSpan={7} className="py-12 text-center text-[#6B7280] italic text-sm">No payroll records found for your account.</td>
                                                    </tr>
                                                )}
                                            </tbody>
                                        </table>
                                    </div>
                                </div>
                            </Card>
                        </div>
                    )}

                    {/* TAB 4: BANK DETAILS */}
                    {activeTab === "bank" && (
                        <div className="min-w-0 w-full space-y-6 animate-in slide-in-from-bottom-2 fade-in duration-300">
                            <Card className="w-full min-w-0 bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden">
                                <CardContent className="min-w-0 p-4 sm:p-6 md:p-8 space-y-6">
                                    <div className="grid min-w-0 grid-cols-1 lg:grid-cols-2 gap-x-8 gap-y-6">
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("bank_holder")} formData={formData} handleChange={handleChange} label="Account Holder Name" name="bank_holder" value={profileData.bank_holder || (profileData.first_name + " " + profileData.last_name)} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("bank_name")} formData={formData} handleChange={handleChange} label="Bank Name" name="bank_name" value={profileData.bank_name || "Not provided"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("bank_account")} formData={formData} handleChange={handleChange} label="Account Number" name="bank_account" value={profileData.bank_account || "Not provided"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("bank_ifsc")} formData={formData} handleChange={handleChange} label="IFSC Code" name="bank_ifsc" value={profileData.bank_ifsc || "Not provided"} placeholder="Enter IFSC" />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("bank_branch")} formData={formData} handleChange={handleChange} label="Branch Name" name="bank_branch" value={profileData.bank_branch || "Not provided"} />
                                        <FieldInfo isEditing={isEditing && (user.role === "Administrator" ? ADMIN_FIELDS : SELF_FIELDS).has("account_type")} formData={formData} handleChange={handleChange} label="Account Type" name="account_type" value={profileData.account_type || "Savings"} />
                                    </div>
                                </CardContent>
                            </Card>
                        </div>
                    )}

                    {/* TAB 5: DOCUMENTS */}
                    {activeTab === "documents" && (
                        <Card className="w-full min-w-0 bg-white border-[#E5E7EB] rounded-2xl shadow-xl overflow-hidden animate-in slide-in-from-bottom-2 fade-in duration-300">
                            <CardContent className="min-w-0 p-0 flex flex-col h-full">
                                <div className="min-w-0 p-4 sm:p-6 border-b border-[#E5E7EB] flex flex-col md:flex-row justify-between items-start md:items-center gap-4 bg-[#F8F6F1]/40">
                                    <div className="flex min-w-0 items-start sm:items-center gap-3">
                                        <div className="p-2 bg-[#2563EB]/10 rounded-lg"><FileText className="h-5 w-5 text-[#2563EB]" /></div>
                                        <div className="min-w-0">
                                            <h3 className="font-bold text-[#1F2937] [overflow-wrap:anywhere]">Employee Documents</h3>
                                            <p className="text-xs text-[#6B7280] mt-0.5 [overflow-wrap:anywhere]">Manage your mandatory and supporting documents.</p>
                                        </div>
                                    </div>
                                    <div className="flex flex-wrap gap-2">
                                        <Badge variant="outline" className="bg-[#16A34A]/10 text-[#16A34A] border-[#16A34A]/20 px-3 py-1 font-medium tracking-wide">{documents.length} Uploaded</Badge>
                                        <Badge variant="outline" className="bg-[#F59E0B]/10 text-[#F59E0B] border-[#F59E0B]/20 px-3 py-1 font-medium tracking-wide">{Math.max(0, 8 - documents.length)} Pending</Badge>
                                    </div>
                                </div>

                                <div className="overflow-x-auto custom-scrollbar">
                                    <table className="w-full text-left border-collapse">
                                        <thead>
                                            <tr className="border-b border-[#E5E7EB] bg-white/60">
                                                <th className="py-4 px-6 text-xs font-bold uppercase tracking-wider text-[#6B7280]">Document Name</th>
                                                <th className="py-4 px-6 text-xs font-bold uppercase tracking-wider text-[#6B7280]">Status</th>
                                                <th className="py-4 px-6 text-xs font-bold uppercase tracking-wider text-[#6B7280] whitespace-nowrap">Uploaded On</th>
                                                <th className="py-4 px-6 text-xs font-bold uppercase tracking-wider text-[#6B7280] text-right">Action</th>
                                            </tr>
                                        </thead>
                                        <tbody className="text-sm divide-y divide-[#E2E8F0]">
                                            {[
                                                "Aadhar Card", "PAN Card", "Bank Passbook", "Offer Letter",
                                                "Passport Photo", "Emergency Contact", "Degree Certificate", "Experience Letter"
                                            ].map((name, idx) => {
                                                const doc = documents.find(d => d.document_name === name);
                                                const isUploaded = !!doc;
                                                return (
                                                    <tr key={idx} className="hover:bg-white/30 transition-colors group">
                                                        <td className="py-4 px-6 text-[#1F2937] font-medium">{name}</td>
                                                        <td className="py-4 px-6">
                                                            {isUploaded ? (
                                                                <Badge variant="outline" className="bg-[#16A34A]/10 text-[#16A34A] border-transparent font-medium flex items-center w-fit gap-1 shadow-none"><CheckCircle2 className="h-3 w-3" /> Uploaded</Badge>
                                                            ) : (
                                                                <Badge variant="outline" className="bg-[#F59E0B]/10 text-[#F59E0B] border-transparent font-medium flex items-center w-fit gap-1 shadow-none"><AlertTriangle className="h-3 w-3" /> Pending</Badge>
                                                            )}
                                                        </td>
                                                        <td className="py-4 px-6 text-[#6B7280] whitespace-nowrap">{isUploaded ? format(new Date(doc.uploaded_at), "dd MMM yyyy") : "—"}</td>
                                                        <td className="py-4 px-6 text-right">
                                                            {isUploaded ? (
                                                                <div className="flex items-center justify-end gap-2">
                                                                    <Button
                                                                        variant="ghost"
                                                                        size="sm"
                                                                        onClick={() => handleViewDocument(doc.id)}
                                                                        className="text-[#2563EB] hover:bg-[#2563EB]/10 h-8 font-medium"
                                                                    >
                                                                        <FileText className="h-3.5 w-3.5 mr-1.5" />
                                                                        View
                                                                    </Button>
                                                                    <Button
                                                                        variant="ghost"
                                                                        size="sm"
                                                                        onClick={() => handleDeleteDocument(doc)}
                                                                        disabled={deletingDocumentId === doc.id}
                                                                        className="text-red-600 hover:text-red-700 hover:bg-red-50 h-8 font-medium disabled:opacity-50"
                                                                        aria-label={`Delete ${name}`}
                                                                    >
                                                                        <Trash2 className="h-3.5 w-3.5 mr-1.5" />
                                                                        {deletingDocumentId === doc.id ? "Deleting..." : "Delete"}
                                                                    </Button>
                                                                </div>
                                                            ) : (
                                                                <div className="flex flex-col items-end gap-1">
                                                                    <div className="relative inline-block">
                                                                        <input
                                                                            type="file"
                                                                            accept={documentUploadRule(name)?.accept}
                                                                            aria-label={`Upload ${name}`}
                                                                            className="absolute inset-0 opacity-0 cursor-pointer"
                                                                            onChange={(e) => {
                                                                                const file = e.target.files?.[0];
                                                                                e.target.value = "";
                                                                                if (file) handleFileUpload(name, file);
                                                                            }}
                                                                        />
                                                                        <Button variant="outline" size="sm" className="border-[#2563EB]/30 text-[#2563EB] bg-[#2563EB]/5 hover:bg-[#2563EB]/10 h-8 font-medium shadow-none"><Upload className="h-3 w-3 mr-1.5" /> Upload Now</Button>
                                                                    </div>
                                                                    {documentUploadRule(name) && (
                                                                        <span className="text-[11px] font-medium text-[#6B7280]">{documentUploadRule(name)!.description} only</span>
                                                                    )}
                                                                </div>
                                                            )}
                                                        </td>
                                                    </tr>
                                                );
                                            })}
                                        </tbody>
                                    </table>
                                </div>

                            </CardContent>
                        </Card>
                    )}

                </div>
            </div>
        </Layout>
    );
}
