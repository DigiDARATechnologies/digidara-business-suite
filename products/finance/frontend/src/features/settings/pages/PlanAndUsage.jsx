import React, { useEffect, useState } from 'react';
import { FiBox, FiCheckCircle, FiAlertTriangle, FiAlertCircle } from 'react-icons/fi';
import PageHeader from '../../../components/ui/PageHeader';
import { getSubscription, getSummary } from '../services/saasService';
import PlanPicker from '../components/PlanPicker';

export default function PlanAndUsage() {
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [subscription, setSubscription] = useState(null);
  const [summary, setSummary] = useState([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        setLoading(true);
        const [subRes, sumRes] = await Promise.all([
          getSubscription(),
          getSummary()
        ]);
        
        if (subRes.success) {
          setSubscription(subRes.subscription);
        }
        if (sumRes.success) {
          setSummary(sumRes.summary);
        }
      } catch (err) {
        console.error('Failed to load plan and usage:', err);
        setError('Unable to load your plan and usage data at this time.');
      } finally {
        setLoading(false);
      }
    };

    fetchData();
  }, []);

  if (loading) {
    return (
      <div className="flex min-h-[400px] items-center justify-center">
        <div className="flex flex-col items-center gap-4">
          <div className="h-8 w-8 animate-spin rounded-full border-4 border-slate-200 border-t-fuchsia-600"></div>
          <p className="text-sm font-medium text-slate-500">Loading plan and usage...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-center">
        <FiAlertCircle className="mx-auto h-8 w-8 text-rose-500" />
        <h3 className="mt-4 text-lg font-bold text-rose-900">Error Loading Data</h3>
        <p className="mt-2 text-sm text-rose-600">{error}</p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        tone="fuchsia"
        eyebrow="Settings"
        title="Plan & Usage"
        description="View your current SaaS plan, feature limits, and track your workspace usage."
      />

      <PlanPicker currentSlug={subscription?.plan?.slug} currentStatus={subscription?.status} />

      {/* Subscription Overview */}
      <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="mb-4 flex items-center gap-2">
          <FiBox className="text-fuchsia-600" size={24} />
          <h2 className="text-xl font-black text-slate-900">Current Plan</h2>
        </div>
        
        <div className="grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-xs font-black uppercase tracking-wide text-slate-500">Plan Name</p>
            <p className="mt-1 text-lg font-bold text-slate-900">{subscription?.plan?.name || 'Unknown'}</p>
          </div>
          <div>
            <p className="text-xs font-black uppercase tracking-wide text-slate-500">Status</p>
            <div className="mt-1 flex items-center gap-1.5">
              <span className={`inline-flex h-2.5 w-2.5 rounded-full ${subscription?.status === 'ACTIVE' ? 'bg-emerald-500' : 'bg-amber-500'}`}></span>
              <p className="text-sm font-bold text-slate-900">{subscription?.status || 'Unknown'}</p>
            </div>
          </div>
          <div>
            <p className="text-xs font-black uppercase tracking-wide text-slate-500">Billing Interval</p>
            <p className="mt-1 text-sm font-bold capitalize text-slate-900">{subscription?.plan?.billingInterval || 'N/A'}</p>
          </div>
          <div>
            <p className="text-xs font-black uppercase tracking-wide text-slate-500">Started On</p>
            <p className="mt-1 text-sm font-bold text-slate-900">
              {subscription?.startDate ? new Date(subscription.startDate).toLocaleDateString() : 'N/A'}
            </p>
          </div>
        </div>
      </section>

      {/* Usage Overview */}
      <section className="rounded-2xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        <div className="border-b border-slate-100 bg-slate-50/50 p-6">
          <h2 className="text-xl font-black text-slate-900">Usage Overview</h2>
          <p className="mt-1 text-sm text-slate-500">Track your feature consumption against your current plan limits.</p>
        </div>
        
        <div className="divide-y divide-slate-100">
          {summary.length === 0 ? (
            <div className="p-8 text-center text-slate-500">No feature limits found for this plan.</div>
          ) : (
            summary.map((item) => {
              const formattedFeature = item.feature.replace(/_/g, ' ').replace(/\b\w/g, l => l.toUpperCase());
              let percentage = 0;
              if (item.hardLimit) {
                percentage = Math.min(100, Math.round((item.usage / item.hardLimit) * 100));
              }

              let barColor = 'bg-emerald-500';
              if (item.hardLimitReached) {
                barColor = 'bg-rose-500';
              } else if (item.softLimitReached) {
                barColor = 'bg-amber-500';
              }

              return (
                <div key={item.feature} className="p-6">
                  <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-2">
                        <h3 className="font-bold text-slate-900">{formattedFeature}</h3>
                        {item.hardLimitReached && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2 py-0.5 text-[10px] font-black uppercase tracking-wide text-rose-700">
                            Limit Reached
                          </span>
                        )}
                        {!item.hardLimitReached && item.softLimitReached && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-black uppercase tracking-wide text-amber-700">
                            Approaching Limit
                          </span>
                        )}
                      </div>
                      <p className="mt-1 text-sm text-slate-500">
                        {item.usage} / {item.hardLimit !== null ? item.hardLimit : 'Unlimited'} used
                      </p>
                    </div>
                    
                    {item.hardLimit !== null && (
                      <div className="flex-1 max-w-sm w-full">
                        <div className="mb-1 flex items-center justify-between text-xs font-medium text-slate-600">
                          <span>{percentage}%</span>
                          <span>{item.remaining} remaining</span>
                        </div>
                        <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                          <div
                            className={`h-full rounded-full ${barColor} transition-all duration-500`}
                            style={{ width: `${percentage}%` }}
                          ></div>
                        </div>
                      </div>
                    )}
                  </div>
                  
                  {item.softLimitReached && !item.hardLimitReached && (
                    <div className="mt-4 flex items-center gap-2 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
                      <FiAlertTriangle className="text-amber-500 shrink-0" />
                      <p>You're approaching your {formattedFeature.toLowerCase()} limit. Consider upgrading your plan to avoid interruption.</p>
                    </div>
                  )}

                  {item.hardLimitReached && (
                    <div className="mt-4 flex items-center gap-2 rounded-lg bg-rose-50 p-3 text-sm text-rose-800">
                      <FiAlertCircle className="text-rose-500 shrink-0" />
                      <p>{formattedFeature} limit reached for your current plan. You will not be able to create new {formattedFeature.toLowerCase()}.</p>
                    </div>
                  )}
                </div>
              );
            })
          )}
        </div>
      </section>
    </div>
  );
}
