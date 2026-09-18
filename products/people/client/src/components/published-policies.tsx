import { useEffect, useState } from "react";
import { Link } from "wouter";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export function PublishedPolicies() {
  const [items, setItems] = useState<any[]>([]);

  useEffect(() => {
    fetchWithAuth("/api/policies")
      .then((response) => (response.ok ? response.json() : null))
      .then((value) => setItems(value?.data || []))
      .catch(() => setItems([]));
  }, []);

  return (
    <Card>
      <CardHeader><CardTitle>Company Policies</CardTitle></CardHeader>
      <CardContent>
        {items.length ? (
          <ul className="space-y-4">
            {items.slice(0, 3).map((item) => (
              <li key={item.id}>
                <Link href="/policies" className="-m-2 block rounded-lg p-2 transition-colors hover:bg-slate-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-500">
                  <p className="font-semibold">{item.title}</p>
                  <p className="whitespace-pre-wrap text-sm text-muted-foreground">{item.content}</p>
                </Link>
              </li>
            ))}
          </ul>
        ) : <p className="text-sm text-muted-foreground">No published policies.</p>}
      </CardContent>
    </Card>
  );
}
