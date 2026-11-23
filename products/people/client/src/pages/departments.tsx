import { useEffect, useState } from "react";
import { Layout } from "@/components/layout";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useToast } from "@/hooks/use-toast";
import { fetchWithAuth } from "@/lib/fetch-with-auth";
import { Building2, Plus, CheckCircle2, XCircle, AlertCircle } from "lucide-react";

export default function Departments() {
  const [items, setItems] = useState<any[]>([]);
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const { toast } = useToast();

  const load = async () => {
    try {
      setError('');
      const r = await fetchWithAuth('/api/departments?include_inactive=true');
      const v = await r.json().catch(() => ({}) as any);
      if (!r.ok || v.success === false) { 
        setError(v.message || 'Failed to load departments. Please try again.'); 
        return; 
      }
      setItems(v.data || []);
    } catch {
      setError('Unable to reach the server. Please check your connection and try again.');
    } finally { 
      setIsLoading(false); 
    }
  };

  useEffect(() => { load(); }, []);

  const create = async () => {
    if (!name.trim()) return;
    try {
      const r = await fetchWithAuth('/api/departments', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name })
      });
      const v = await r.json().catch(() => ({}) as any);
      if (!r.ok || v.success === false) { 
        toast({ title: 'Could not add department', description: v.message || 'Please review the name and try again.', variant: 'destructive' }); 
        return; 
      }
      setName(''); 
      load();
      toast({ title: 'Department created', description: `"${name}" has been added.` });
    } catch {
      toast({ title: 'Could not add department', description: 'Unable to reach the server. Please try again.', variant: 'destructive' });
    }
  };

  const toggle = async (x: any) => {
    try {
      const r = await fetchWithAuth(`/api/departments/${x.id}/active`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_active: !x.is_active })
      });
      const v = await r.json().catch(() => ({}) as any);
      if (!r.ok || v.success === false) { 
        toast({ title: 'Update failed', description: v.message || 'Please try again.', variant: 'destructive' }); 
        return; 
      }
      load();
      toast({ title: 'Status updated', description: `${x.name} is now ${!x.is_active ? 'active' : 'inactive'}.` });
    } catch {
      toast({ title: 'Update failed', description: 'Unable to reach the server. Please try again.', variant: 'destructive' });
    }
  };

  return (
    <Layout>
      <div className="space-y-6 max-w-4xl pb-12">
        <div>
          <h1 className="text-2xl font-bold font-display text-slate-900 tracking-tight">Department Settings</h1>
          <p className="text-slate-500 mt-1 text-xs font-medium">Manage corporate organizational units and employee department assignments.</p>
        </div>

        {error && (
          <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0 text-rose-600" />
            <span>{error}</span>
          </div>
        )}

        <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
          <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80">
            <CardTitle className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Plus className="w-4 h-4 text-blue-600" />
              Add Department
            </CardTitle>
          </CardHeader>
          <CardContent className="p-4 sm:p-5">
            <div className="flex gap-2">
              <Input
                value={name}
                onChange={e => setName(e.target.value)}
                placeholder="e.g. Platform Engineering, Marketing, Finance"
                className="h-9 rounded-lg border-slate-200 text-xs"
                onKeyDown={e => { if (e.key === 'Enter') create(); }}
              />
              <Button onClick={create} disabled={!name.trim()} className="h-9 px-4 rounded-lg bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium shrink-0 shadow-xs">
                Create Department
              </Button>
            </div>
          </CardContent>
        </Card>

        <Card className="bg-white border-slate-200/90 shadow-xs rounded-xl overflow-hidden">
          <CardHeader className="p-4 sm:p-5 border-b border-slate-200/80 flex flex-row items-center justify-between">
            <CardTitle className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <Building2 className="w-4 h-4 text-blue-600" />
              Active Departments ({items.length})
            </CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            {isLoading ? (
              <p className="p-6 text-xs text-slate-400 font-medium text-center">Loading departments…</p>
            ) : items.length === 0 ? (
              <p className="p-6 text-xs text-slate-400 font-medium text-center">
                No departments yet. Add your first department above — it will become selectable on employee profiles.
              </p>
            ) : (
              <div className="divide-y divide-slate-100">
                {items.map(x => (
                  <div className="flex items-center justify-between px-5 py-3 hover:bg-slate-50/60 transition-colors" key={x.id}>
                    <div className="flex items-center gap-2.5">
                      <div className="w-7 h-7 rounded-lg bg-slate-100 text-slate-600 flex items-center justify-center text-xs font-semibold">
                        <Building2 className="w-3.5 h-3.5" />
                      </div>
                      <div>
                        <span className="text-xs font-semibold text-slate-900">{x.name}</span>
                        {!x.is_active && (
                          <span className="ml-2 text-[10px] text-slate-400 font-medium">(Inactive)</span>
                        )}
                      </div>
                    </div>
                    <Button
                      size="sm"
                      variant="outline"
                      className={`h-7.5 px-3 rounded-lg text-xs font-medium border ${
                        x.is_active
                          ? 'border-slate-200 text-slate-600 hover:bg-slate-50'
                          : 'border-emerald-200 text-emerald-700 hover:bg-emerald-50'
                      }`}
                      onClick={() => toggle(x)}
                    >
                      {x.is_active ? 'Deactivate' : 'Activate'}
                    </Button>
                  </div>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </Layout>
  );
}