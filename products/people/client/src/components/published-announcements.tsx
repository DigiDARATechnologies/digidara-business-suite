import { useEffect, useState } from "react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function PublishedAnnouncements() {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => { fetchWithAuth('/api/notifications/announcements').then(r => r.ok ? r.json() : null).then(v => setItems(v?.data || [])).catch(() => setItems([])); }, []);
  return <Card><CardHeader><CardTitle>Announcements</CardTitle></CardHeader><CardContent>{items.length ? <ul className="space-y-3">{items.slice(0, 5).map(item => <li key={item.id}><p className="font-semibold">{item.title}</p><p className="text-sm text-muted-foreground">{item.message}</p></li>)}</ul> : <p className="text-sm text-muted-foreground">No published announcements.</p>}</CardContent></Card>;
}
