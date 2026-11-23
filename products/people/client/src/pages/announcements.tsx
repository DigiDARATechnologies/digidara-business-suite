import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { useAuth } from "@/hooks/use-auth-hook";
import { Megaphone, Plus, Paperclip, Eye, Trash2, Edit3, CheckCircle2, AlertCircle } from "lucide-react";
import { toast } from "sonner";

export default function Announcements() {
  const { user } = useAuth();
  const userRoleStr = String(user?.role_key || user?.role || "").toLowerCase();
  const manage = ["admin", "administrator", "company_admin", "hr_admin", "platform_super_admin"].includes(userRoleStr) || userRoleStr.includes("admin");
  const [items, setItems] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [message, setMessage] = useState("");
  const [editing, setEditing] = useState<any | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editMessage, setEditMessage] = useState("");
  const [uploading, setUploading] = useState<number | null>(null);

  const load = () => fetchWithAuth("/api/notifications/announcements").then(r => r.json()).then(v => setItems(v.data || []));
  useEffect(() => { load(); }, []);

  const create = async () => {
    const r = await fetchWithAuth("/api/notifications/announcements", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, message })
    });
    if (r.ok) { 
      setTitle(""); 
      setMessage(""); 
      load(); 
      toast.success("Announcement published successfully.");
    }
  };

  const publish = async (id: number, published: boolean) => {
    await fetchWithAuth(`/api/notifications/announcements/${id}/published`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ published })
    });
    load();
  };

  const startEdit = (item: any) => {
    setEditing(item);
    setEditTitle(item.title);
    setEditMessage(item.message);
  };

  const saveEdit = async () => {
    if (!editTitle.trim() || !editMessage.trim()) return;
    const r = await fetchWithAuth(`/api/notifications/announcements/${editing.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: editTitle.trim(), message: editMessage.trim(), urgency: editing.urgency || "info" })
    });
    if (r.ok) { 
      setEditing(null); 
      load(); 
      toast.success("Changes saved.");
    }
  };

  const upload = async (item: any, file?: File) => {
    if (!file) return;
    setUploading(item.id);
    const form = new FormData();
    form.append("file", file);
    const r = await fetchWithAuth(`/api/notifications/announcements/${item.id}/attachment`, { method: "POST", body: form });
    setUploading(null);
    if (r.ok) {
      load();
      toast.success("Attachment uploaded.");
    }
  };

  const view = async (item: any) => {
    const r = await fetchWithAuth(`/api/notifications/announcements/${item.id}/attachment`);
    if (!r.ok) return;
    const url = URL.createObjectURL(await r.blob());
    window.open(url, "_blank", "noopener,noreferrer");
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  };

  const remove = async (id: number, itemTitle: string) => {
    if (!window.confirm(`Delete announcement "${itemTitle}"? This will remove it permanently.`)) return;
    const r = await fetchWithAuth(`/api/notifications/announcements/${id}`, { method: "DELETE" });
    if (r.ok) { 
      if (editing?.id === id) setEditing(null); 
      load(); 
      toast.success("Announcement deleted.");
    }
  };

  const removeAttachment = async (id: number) => {
    if (!window.confirm("Remove this document? The announcement text will be kept.")) return;
    const r = await fetchWithAuth(`/api/notifications/announcements/${id}/attachment`, { method: "DELETE" });
    if (r.ok) {
      load();
      toast.success("Attachment removed.");
    }
  };

  return (
    <Layout>
      <div className="space-y-6 max-w-4xl pb-12">
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center">
          <div>
            <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Announcements & Notices</h1>
            <p className="text-slate-500 mt-1 text-xs font-medium">Broadcast corporate news, policy updates, and executive briefings.</p>
          </div>
        </div>

        {manage && (
          <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
            <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80">
              <CardTitle className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Megaphone className="w-4 h-4 text-blue-600" />
                {editing ? "Edit Announcement" : "Create New Announcement"}
              </CardTitle>
            </CardHeader>
            <CardContent className="p-4 sm:p-5 space-y-3">
              {editing ? (
                <>
                  <Input 
                    value={editTitle} 
                    onChange={e => setEditTitle(e.target.value)} 
                    placeholder="Announcement title" 
                    className="h-9 rounded-lg border-slate-200 text-xs" 
                  />
                  <Textarea 
                    value={editMessage} 
                    onChange={e => setEditMessage(e.target.value)} 
                    placeholder="Announcement content..." 
                    className="min-h-[100px] rounded-lg border-slate-200 text-xs p-3" 
                  />
                  <div className="flex gap-2 justify-end">
                    <Button variant="outline" size="sm" onClick={() => setEditing(null)} className="h-8 rounded-lg text-xs font-medium border-slate-200 text-slate-600">
                      Cancel
                    </Button>
                    <Button size="sm" onClick={saveEdit} className="h-8 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium">
                      Save Changes
                    </Button>
                  </div>
                </>
              ) : (
                <>
                  <Input 
                    value={title} 
                    onChange={e => setTitle(e.target.value)} 
                    placeholder="e.g. Annual Company Offsite 2026 Details" 
                    className="h-9 rounded-lg border-slate-200 text-xs" 
                  />
                  <Textarea 
                    value={message} 
                    onChange={e => setMessage(e.target.value)} 
                    placeholder="Draft your announcement message for all employees..." 
                    className="min-h-[90px] rounded-lg border-slate-200 text-xs p-3" 
                  />
                  <div className="flex justify-end">
                    <Button 
                      size="sm"
                      onClick={create} 
                      disabled={!title.trim() || !message.trim()} 
                      className="h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium shadow-xs"
                    >
                      <Plus className="w-3.5 h-3.5 mr-1.5" />
                      Publish Announcement
                    </Button>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        )}

        <div className="space-y-3.5">
          {items.map(item => (
            <Card key={item.id} className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
              <CardContent className="p-4 sm:p-5">
                <div className="flex flex-col sm:flex-row justify-between sm:items-start gap-2">
                  <div className="flex items-start gap-2.5">
                    <div className="w-8 h-8 rounded-lg bg-blue-50 text-blue-600 flex items-center justify-center shrink-0 border border-blue-100">
                      <Megaphone className="w-4 h-4" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">{item.title}</h3>
                      <div className="flex items-center gap-2 mt-0.5">
                        <span className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium ${
                          item.status === "Published" ? "bg-emerald-50 text-emerald-700 border border-emerald-200" : "bg-slate-100 text-slate-600"
                        }`}>
                          <span className={`w-1 h-1 rounded-full ${item.status === "Published" ? "bg-emerald-500" : "bg-slate-400"}`} />
                          {item.status || "Published"}
                        </span>
                        {item.created_at && (
                          <span className="text-[11px] text-slate-400 font-normal">
                            {String(item.created_at).slice(0, 10)}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {manage && (
                    <div className="flex items-center gap-1.5 self-end sm:self-auto">
                      <Button size="sm" variant="ghost" onClick={() => startEdit(item)} className="h-7 px-2 text-xs text-slate-600 hover:text-slate-900">
                        <Edit3 className="w-3.5 h-3.5 mr-1" /> Edit
                      </Button>
                      <Button size="sm" variant="outline" onClick={() => publish(item.id, item.status !== "Published")} className="h-7 px-2.5 text-xs text-slate-700 border-slate-200">
                        {item.status === "Published" ? "Unpublish" : "Publish"}
                      </Button>
                      <Button size="sm" variant="ghost" onClick={() => remove(item.id, item.title)} className="h-7 px-2 text-xs text-rose-600 hover:bg-rose-50">
                        <Trash2 className="w-3.5 h-3.5" />
                      </Button>
                    </div>
                  )}
                </div>

                <p className="mt-3 text-xs text-slate-600 leading-relaxed pl-10.5">
                  {item.message}
                </p>

                {item.attachment_name && (
                  <div className="mt-3.5 pl-10.5 flex flex-wrap items-center gap-2">
                    <Button size="sm" variant="outline" onClick={() => view(item)} className="h-7 text-xs border-slate-200 text-blue-600 bg-blue-50/50 hover:bg-blue-100/70">
                      <Paperclip className="w-3.5 h-3.5 mr-1" />
                      {item.attachment_name}
                    </Button>
                    {manage && (
                      <Button size="sm" variant="ghost" onClick={() => removeAttachment(item.id)} className="h-7 text-xs text-slate-400 hover:text-rose-600">
                        Remove
                      </Button>
                    )}
                  </div>
                )}
                {!item.attachment_name && manage && (
                  <div className="mt-3 pl-10.5">
                    <label className="cursor-pointer">
                      <input className="hidden" type="file" accept=".pdf,.png,.jpg,.jpeg,.doc,.docx" onChange={e => upload(item, e.target.files?.[0])} />
                      <span className="inline-flex items-center text-xs text-slate-500 hover:text-blue-600 font-medium">
                        <Paperclip className="w-3 h-3 mr-1" /> Attach Document
                      </span>
                    </label>
                  </div>
                )}
              </CardContent>
            </Card>
          ))}
          {!items.length && (
            <Card className="bg-white border-slate-200/90 rounded-xl p-8 text-center shadow-xs">
              <Megaphone className="w-8 h-8 text-slate-300 mx-auto mb-2" />
              <p className="text-xs text-slate-500 font-medium">No announcements published yet.</p>
            </Card>
          )}
        </div>
      </div>
    </Layout>
  );
}