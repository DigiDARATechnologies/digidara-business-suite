import { useEffect, useState } from "react";
import { Link } from "wouter";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export function PublishedAnnouncements() {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => {
    fetchWithAuth('/api/notifications/announcements')
      .then(r => r.ok ? r.json() : null)
      .then(v => {
        const all = v?.data || [];
        // Only show published announcements in dashboards
        setItems(all.filter((item: any) => item.status === 'Published' || !item.status));
      })
      .catch(() => setItems([]));
  }, []);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Announcements</CardTitle>
      </CardHeader>
      <CardContent>
        {items.length ? (
          <ul className="space-y-3">
            {items.slice(0, 5).map((item) => (
              <li key={item.id}>
                <Link href="/announcements" className="block rounded-lg p-2 -m-2 transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">
                  <p className="font-semibold">{item.title}</p>
                  <p className="text-sm text-muted-foreground">{item.message}</p>
                </Link>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">No published announcements.</p>
        )}
      </CardContent>
    </Card>
  );
}
