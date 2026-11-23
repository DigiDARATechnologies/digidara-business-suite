import { useEffect, useState } from "react";
import { Link } from "wouter";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Megaphone, ArrowRight, BellRing } from "lucide-react";

export function PublishedAnnouncements() {
  const [items, setItems] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    fetchWithAuth('/api/notifications/announcements')
      .then(r => r.ok ? r.json() : null)
      .then(v => {
        const all = v?.data || [];
        setItems(all.filter((item: any) => item.status === 'Published' || !item.status));
      })
      .catch(() => setItems([]))
      .finally(() => setLoading(false));
  }, []);

  const latest = items[0];

  return (
    <div className="bg-white border border-slate-200/90 rounded-2xl shadow-xs overflow-hidden flex flex-col justify-between hover:border-slate-300 transition-all p-4 sm:p-5 h-[180px]">
      <div className="flex items-center justify-between pb-2.5 border-b border-slate-100">
        <div className="flex items-center gap-2">
          <div className="h-7 w-7 rounded-lg bg-blue-50 text-blue-600 border border-blue-100 flex items-center justify-center shrink-0">
            <Megaphone className="h-3.5 w-3.5" />
          </div>
          <div>
            <h3 className="text-sm font-bold text-slate-900 leading-tight">Announcements</h3>
          </div>
        </div>
        <span className="text-[10px] font-semibold text-blue-700 bg-blue-50 border border-blue-200/80 px-2 py-0.5 rounded-full">
          {items.length} Published
        </span>
      </div>

      <div className="py-1 flex-1 flex flex-col justify-center">
        {loading ? (
          <div className="text-xs text-slate-400 text-center">Loading announcements...</div>
        ) : latest ? (
          <div className="space-y-1">
            <div className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-blue-600 shrink-0" />
              <h4 className="text-xs font-semibold text-slate-900 truncate">{latest.title}</h4>
            </div>
            <p className="text-[11px] text-slate-500 line-clamp-2 leading-relaxed pl-3">
              {latest.message}
            </p>
          </div>
        ) : (
          <div className="text-center py-1">
            <BellRing className="w-5 h-5 text-slate-300 mx-auto mb-1" />
            <p className="text-xs text-slate-400 font-medium">No published announcements.</p>
          </div>
        )}
      </div>

      <div className="pt-2 border-t border-slate-100 flex justify-end">
        <Link href="/announcements" className="inline-flex items-center gap-1 text-xs font-semibold text-blue-600 hover:text-blue-700 hover:underline">
          View All Announcements
          <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
    </div>
  );
}
