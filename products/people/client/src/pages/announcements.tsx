import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { useAuth } from "@/hooks/use-auth-hook";

export default function Announcements() {
  const { user } = useAuth();
  const manage = ["admin", "administrator"].includes(String(user?.role || "").toLowerCase());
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
    if (r.ok) { setTitle(""); setMessage(""); load(); }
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
    if (r.ok) { setEditing(null); load(); }
  };

  const upload = async (item: any, file?: File) => {
    if (!file) return;
    setUploading(item.id);
    const form = new FormData();
    form.append("file", file);
    const r = await fetchWithAuth(`/api/notifications/announcements/${item.id}/attachment`, { method: "POST", body: form });
    setUploading(null);
    if (r.ok) load();
  };

  const view = async (item: any) => {
    const r = await fetchWithAuth(`/api/notifications/announcements/${item.id}/attachment`);
    if (!r.ok) return;
    const url = URL.createObjectURL(await r.blob());
    window.open(url, "_blank", "noopener,noreferrer");
    setTimeout(() => URL.revokeObjectURL(url), 60000);
  };

  const remove = async (id: number, title: string) => {
    if (!window.confirm(`Delete announcement "${title}"? This will remove it permanently, including its attachment.`)) return;
    const r = await fetchWithAuth(`/api/notifications/announcements/${id}`, { method: "DELETE" });
    if (r.ok) { if (editing?.id === id) setEditing(null); load(); }
  };

  const removeAttachment = async (id: number) => {
    if (!window.confirm("Remove this document? The announcement text will be kept.")) return;
    const r = await fetchWithAuth(`/api/notifications/announcements/${id}/attachment`, { method: "DELETE" });
    if (r.ok) load();
  };

  return (
    <Layout>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Announcements</h1>
          <p className="text-muted-foreground">Company updates for your tenant.</p>
        </div>
        {manage && (
          <Card>
            <CardHeader>
              <CardTitle>{editing ? "Edit announcement" : "Create announcement"}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {editing ? (
                <>
                  <Input value={editTitle} onChange={e => setEditTitle(e.target.value)} placeholder="Title" />
                  <Textarea value={editMessage} onChange={e => setEditMessage(e.target.value)} placeholder="Message" />
                  <div className="flex gap-2">
                    <Button onClick={saveEdit}>Save changes</Button>
                    <Button variant="outline" onClick={() => setEditing(null)}>Cancel</Button>
                  </div>
                </>
              ) : (
                <>
                  <Input value={title} onChange={e => setTitle(e.target.value)} placeholder="Title" />
                  <Textarea value={message} onChange={e => setMessage(e.target.value)} placeholder="Message" />
                  <Button onClick={create} disabled={!title.trim() || !message.trim()}>Save draft</Button>
                </>
              )}
            </CardContent>
          </Card>
        )}
        <Card>
          <CardContent className="space-y-4 pt-6">
            {items.map(item => (
              <article key={item.id} className="border-b pb-4">
                <div className="flex justify-between gap-3">
                  <strong>{item.title}</strong>
                  {manage && (
                    <span className="flex gap-2">
                      <Button size="sm" variant="outline" onClick={() => startEdit(item)}>Edit</Button>
                      <Button size="sm" variant="outline" onClick={() => publish(item.id, item.status !== "Published")}>
                        {item.status === "Published" ? "Unpublish" : "Publish"}
                      </Button>
                      <Button size="sm" variant="destructive" onClick={() => remove(item.id, item.title)}>Delete</Button>
                    </span>
                  )}
                </div>
                <p className="mt-2 text-sm text-muted-foreground">{item.message}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  <small>{item.status || "Published"}</small>
                  {item.attachment_name && (
                    <div className="flex gap-2">
                      <Button size="sm" variant="outline" onClick={() => view(item)}>
                        View document: {item.attachment_name}
                      </Button>
                      {manage && (
                        <>
                          <Button size="sm" variant="outline" onClick={() => removeAttachment(item.id)}>
                            Remove attachment
                          </Button>
                          <label>
                            <input className="hidden" type="file" accept=".pdf,.png,.jpg,.jpeg,.doc,.docx" onChange={e => upload(item, e.target.files?.[0])} />
                            <Button size="sm" variant="outline" asChild disabled={uploading === item.id}>
                              <span>{uploading === item.id ? "Uploading..." : "Replace document"}</span>
                            </Button>
                          </label>
                        </>
                      )}
                    </div>
                  )}
                  {!item.attachment_name && manage && (
                    <label>
                      <input className="hidden" type="file" accept=".pdf,.png,.jpg,.jpeg,.doc,.docx" onChange={e => upload(item, e.target.files?.[0])} />
                      <Button size="sm" variant="outline" asChild disabled={uploading === item.id}>
                        <span>{uploading === item.id ? "Uploading..." : "Upload document"}</span>
                      </Button>
                    </label>
                  )}
                </div>
              </article>
            ))}
            {!items.length && <p className="text-muted-foreground">No announcements.</p>}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}
