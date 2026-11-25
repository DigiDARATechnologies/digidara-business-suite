import { useEffect, useState } from "react";
import { Link } from "wouter";
import { Megaphone } from "lucide-react";
import { fetchWithAuth } from "@/lib/fetch-with-auth";

export function PublishedAnnouncements() {
  const [items, setItems] = useState<any[]>([]);
  useEffect(() => {
    fetchWithAuth("/api/notifications/announcements")
      .then((r) => (r.ok ? r.json() : null))
      .then((v) => setItems(v?.data || []))
      .catch(() => setItems([]));
  }, []);

  if (!items.length) {
    return (
      <div className="kit-card flex items-center gap-3 px-4 py-3 text-sm text-[#64748B]">
        <Megaphone className="h-4 w-4 text-[#2456E5]" />
        <span>No published announcements.</span>
        <Link href="/announcements" className="ml-auto text-xs font-semibold text-[#2456E5] hover:underline">Manage</Link>
      </div>
    );
  }
  return (
    <section className="kit-card p-5">
      <h3 className="mb-3 flex items-center gap-2 text-[15px] font-semibold text-[#0F172A]"><Megaphone className="h-4 w-4 text-[#2456E5]" /> Announcements</h3>
      <ul className="space-y-3">
        {items.slice(0, 5).map((item) => (
          <li key={item.id}>
            <Link href="/announcements" className="-m-2 block rounded-lg p-2 transition-colors hover:bg-[#F5F8FF] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#2456E5]">
              <p className="font-semibold text-[#0F172A]">{item.title}</p>
              <p className="text-sm text-[#64748B]">{item.message}</p>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  );
}
