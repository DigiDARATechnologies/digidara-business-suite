import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { useAuth } from "@/hooks/use-auth-hook";
import { Sparkles } from "lucide-react";
import { PolicyAiExplainerModal } from "@/components/PolicyAiExplainerModal";

export default function Policies() {
  const { user } = useAuth();
  const userRoleStr = String(user?.role_key || user?.role || "").toLowerCase();
  const manage =
    ["admin", "administrator", "company_admin", "hr_admin", "platform_super_admin"].includes(userRoleStr) ||
    userRoleStr.includes("admin");

  const [items, setItems] = useState<any[]>([]);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const [editing, setEditing] = useState<any | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");
  const [uploading, setUploading] = useState<number | null>(null);
  const [aiPolicy, setAiPolicy] = useState<any | null>(null);

  const load = () =>
    fetchWithAuth("/api/policies")
      .then((r) => r.json())
      .then((v) => setItems(v.data || []));

  useEffect(() => {
    load();
  }, []);

  const create = async () => {
    const r = await fetchWithAuth("/api/policies", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title, content }),
    });
    if (r.ok) {
      setTitle("");
      setContent("");
      load();
    }
  };

  const publish = async (id: number, is_published: boolean) => {
    await fetchWithAuth(`/api/policies/${id}/published`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ is_published }),
    });
    load();
  };

  const startEdit = (item: any) => {
    setEditing(item);
    setEditTitle(item.title);
    setEditContent(item.content);
  };

  const saveEdit = async () => {
    if (!editTitle.trim() || !editContent.trim()) return;
    const r = await fetchWithAuth(`/api/policies/${editing.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ title: editTitle.trim(), content: editContent.trim() }),
    });
    if (r.ok) {
      setEditing(null);
      load();
    }
  };

  const upload = async (item: any, file?: File) => {
    if (!file) return;
    setUploading(item.id);
    const form = new FormData();
    form.append("file", file);
    const r = await fetchWithAuth(`/api/policies/${item.id}/attachment`, {
      method: "POST",
      body: form,
    });
    setUploading(null);
    if (r.ok) load();
  };

  const view = async (item: any) => {
    const r = await fetchWithAuth(`/api/policies/${item.id}/attachment`);
    if (!r.ok) return;
    const url = URL.createObjectURL(await r.blob());
    window.open(url, "_blank", "noopener,noreferrer");
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  };

  const removeAttachment = async (id: number) => {
    if (!window.confirm("Remove this document? The policy itself will remain.")) return;
    const r = await fetchWithAuth(`/api/policies/${id}/attachment`, {
      method: "DELETE",
    });
    if (r.ok) load();
  };

  const remove = async (id: number, title: string) => {
    if (!window.confirm(`Delete policy "${title}"? This will remove it permanently, including its attachment.`)) return;
    const r = await fetchWithAuth(`/api/policies/${id}`, {
      method: "DELETE",
    });
    if (r.ok) {
      if (editing?.id === id) setEditing(null);
      load();
    }
  };

  return (
    <Layout>
      <div className="space-y-6 max-w-4xl pb-16">
        <div>
          <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Company Policies & Compliance</h1>
          <p className="text-slate-500 mt-1 text-xs font-medium">Official organizational guidelines, operational protocols, and employee handbooks.</p>
        </div>

        {manage && (
          <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
            <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80">
              <CardTitle className="text-sm font-bold text-slate-900">{editing ? "Edit Policy Document" : "Create New Policy"}</CardTitle>
            </CardHeader>
            <CardContent className="p-4 sm:p-5 space-y-3">
              {editing ? (
                <>
                  <Input
                    value={editTitle}
                    onChange={(e) => setEditTitle(e.target.value)}
                    placeholder="Policy title"
                    className="h-9 rounded-lg border-slate-200 text-xs"
                  />
                  <Textarea
                    value={editContent}
                    onChange={(e) => setEditContent(e.target.value)}
                    placeholder="Policy content and regulatory terms..."
                    className="min-h-[120px] rounded-lg border-slate-200 text-xs p-3"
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
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="e.g. Remote Work Policy, Code of Conduct"
                    className="h-9 rounded-lg border-slate-200 text-xs"
                  />
                  <Textarea
                    value={content}
                    onChange={(e) => setContent(e.target.value)}
                    placeholder="Write or paste policy guidelines..."
                    className="min-h-[100px] rounded-lg border-slate-200 text-xs p-3"
                  />
                  <div className="flex justify-end">
                    <Button size="sm" onClick={create} disabled={!title.trim() || !content.trim()} className="h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium shadow-xs">
                      Publish Policy
                    </Button>
                  </div>
                </>
              )}
            </CardContent>
          </Card>
        )}

        <div className="space-y-4">
          {items.map((item) => (
            <Card key={item.id} className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
              <CardContent className="p-5">
                <div className="flex flex-col sm:flex-row justify-between sm:items-center gap-3">
                  <div>
                    <h2 className="font-bold text-sm text-slate-900">{item.title}</h2>
                    <span className={`inline-flex items-center gap-1 mt-1 px-2 py-0.5 rounded-full text-[10px] font-medium ${
                      item.is_published ? "bg-emerald-50 text-emerald-700 border border-emerald-200" : "bg-slate-100 text-slate-600"
                    }`}>
                      <span className={`w-1 h-1 rounded-full ${item.is_published ? "bg-emerald-500" : "bg-slate-400"}`} />
                      {item.is_published ? "Active Policy" : "Draft / Inactive"}
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Button
                      size="sm"
                      variant="outline"
                      className="h-7 text-xs border-indigo-200 text-indigo-700 bg-indigo-50/50 hover:bg-indigo-100/70 flex items-center gap-1.5"
                      onClick={() => setAiPolicy(item)}
                    >
                      <Sparkles className="h-3 w-3 text-indigo-600" />
                      Explain with AI
                    </Button>
                    {manage && (
                      <>
                        <Button size="sm" variant="ghost" onClick={() => startEdit(item)} className="h-7 px-2 text-xs text-slate-600 hover:text-slate-900">
                          Edit
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => publish(item.id, !item.is_published)}
                          className="h-7 px-2.5 text-xs text-slate-700 border-slate-200"
                        >
                          {item.is_published ? "Deactivate" : "Publish"}
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => remove(item.id, item.title)} className="h-7 px-2 text-xs text-rose-600 hover:bg-rose-50">
                          Delete
                        </Button>
                      </>
                    )}
                  </div>
                </div>

                <p className="mt-3 whitespace-pre-wrap text-xs text-slate-600 leading-relaxed">{item.content}</p>

                <div className="mt-3.5 pt-3 border-t border-slate-100 flex flex-wrap items-center gap-2">
                  {item.attachment_name && (
                    <Button size="sm" variant="outline" onClick={() => view(item)} className="h-7 text-xs border-slate-200 text-blue-600 bg-blue-50/40 hover:bg-blue-100/60">
                      View PDF: {item.attachment_name}
                    </Button>
                  )}
                  {manage && item.attachment_name && (
                    <Button
                      size="sm"
                      variant="ghost"
                      className="h-7 text-xs text-slate-400 hover:text-rose-600"
                      onClick={() => removeAttachment(item.id)}
                    >
                      Remove document
                    </Button>
                  )}
                  {manage && (
                    <label className="cursor-pointer">
                      <input
                        className="hidden"
                        type="file"
                        accept=".pdf,.png,.jpg,.jpeg,.doc,.docx"
                        onChange={(e) => upload(item, e.target.files?.[0])}
                      />
                      <span className="inline-flex items-center text-xs text-slate-500 hover:text-blue-600 font-medium">
                        {uploading === item.id
                          ? "Uploading…"
                          : item.attachment_name
                          ? "Replace document"
                          : "Upload document"}
                      </span>
                    </label>
                  )}
                </div>
              </CardContent>
            </Card>
          ))}
          {!items.length && (
            <Card className="bg-white border-slate-200/90 rounded-xl p-8 text-center shadow-xs">
              <p className="text-xs text-slate-500 font-medium">No published policies available.</p>
            </Card>
          )}
        </div>

        <PolicyAiExplainerModal
          isOpen={!!aiPolicy}
          onClose={() => setAiPolicy(null)}
          policy={aiPolicy}
        />
      </div>
    </Layout>
  );
}
