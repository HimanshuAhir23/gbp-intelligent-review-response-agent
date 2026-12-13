import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts';
import {
  MessageSquareText,
  Sparkles,
  Clock,
  CheckCircle2,
  XCircle,
  Send,
  AlertTriangle,
  RefreshCw,
} from 'lucide-react';
import { dashboardApi } from '../services/api';
import type { DashboardMetrics } from '../types';
import {
  ApprovalBadge,
  GuardrailBadge,
  PublishingBadge,
  SentimentBadge,
  UniquenessPill,
} from '../components/StatusBadges';

const SENTIMENT_COLORS: Record<string, string> = {
  Positive: '#10b981',
  Negative: '#f43f5e',
  Neutral: '#64748b',
  Mixed: '#f59e0b',
};

export const DashboardPage: React.FC = () => {
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadMetrics = async () => {
    setLoading(true);
    setError('');
    try {
      const data = await dashboardApi.getMetrics();
      setMetrics(data);
    } catch {
      setError('Failed to load dashboard metrics from backend.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMetrics();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6">
        <div className="h-8 w-48 animate-pulse rounded bg-slate-200" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[...Array(7)].map((_, i) => (
            <div key={i} className="h-24 animate-pulse rounded-xl bg-white border border-slate-200" />
          ))}
        </div>
      </div>
    );
  }

  if (error || !metrics) {
    return (
      <div className="rounded-xl border border-rose-200 bg-rose-50 p-6 text-rose-800">
        <p className="font-medium">{error || 'Unable to load dashboard.'}</p>
        <button
          onClick={loadMetrics}
          className="mt-3 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700"
        >
          Retry
        </button>
      </div>
    );
  }

  const cards = [
    { label: 'Total Reviews', value: metrics.total_reviews, icon: MessageSquareText, color: 'text-slate-700' },
    { label: 'Responses Generated', value: metrics.total_responses, icon: Sparkles, color: 'text-indigo-600' },
    { label: 'Pending Approval', value: metrics.pending_approval, icon: Clock, color: 'text-amber-600' },
    { label: 'Approved', value: metrics.approved_responses, icon: CheckCircle2, color: 'text-emerald-600' },
    { label: 'Rejected', value: metrics.rejected_responses, icon: XCircle, color: 'text-rose-600' },
    { label: 'Published', value: metrics.published_responses, icon: Send, color: 'text-indigo-700' },
    { label: 'Flagged for Review', value: metrics.flagged_responses, icon: AlertTriangle, color: 'text-amber-700' },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Operations Dashboard</h1>
          <p className="text-sm text-slate-500">
            Live review ingestion, semantic uniqueness, guardrails, and approval metrics.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <span
            className={`rounded-full px-3 py-1 text-xs font-medium ${
              metrics.gbp_publishing_configured
                ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20'
                : 'bg-slate-100 text-slate-600 ring-1 ring-slate-300'
            }`}
          >
            GBP Publishing: {metrics.gbp_publishing_configured ? 'Configured' : 'Not Configured'}
          </span>
          <button
            onClick={loadMetrics}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className="h-4 w-4" />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium uppercase tracking-wider text-slate-500">
                {c.label}
              </span>
              <c.icon className={`h-4 w-4 ${c.color}`} />
            </div>
            <div className="mt-2 text-2xl font-bold text-slate-900">{c.value}</div>
          </div>
        ))}
      </div>

      {/* Sentiment Distribution + Recent Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h2 className="text-sm font-semibold text-slate-900">Sentiment Distribution</h2>
          <p className="text-xs text-slate-500 mb-4">Analyzed customer feedback breakdown</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={metrics.sentiment_distribution}>
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 12 }} />
                <Tooltip />
                <Bar dataKey="value" radius={[6, 6, 0, 0]}>
                  {metrics.sentiment_distribution.map((entry) => (
                    <Cell key={entry.name} fill={SENTIMENT_COLORS[entry.name] || '#6366f1'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="lg:col-span-2 rounded-xl border border-slate-200 bg-white p-5 shadow-sm overflow-hidden">
          <h2 className="text-sm font-semibold text-slate-900">Recent Response Activity</h2>
          <p className="text-xs text-slate-500 mb-4">Latest generated replies and verification states</p>
          {metrics.recent_activity.length === 0 ? (
            <div className="py-12 text-center text-sm text-slate-500">
              No responses generated yet. Import reviews or generate a response to see activity.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-200 text-xs font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="pb-2 pr-3">Review ID</th>
                    <th className="pb-2 pr-3">Store</th>
                    <th className="pb-2 pr-3">Sentiment</th>
                    <th className="pb-2 pr-3">Uniqueness</th>
                    <th className="pb-2 pr-3">Guardrail</th>
                    <th className="pb-2 pr-3">Approval</th>
                    <th className="pb-2">Publishing</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {metrics.recent_activity.map((item) => (
                    <tr key={item.id} className="hover:bg-slate-50">
                      <td className="py-2.5 pr-3 font-mono text-xs text-slate-700">
                        {item.external_review_id}
                      </td>
                      <td className="py-2.5 pr-3 font-medium text-slate-800">{item.business_name}</td>
                      <td className="py-2.5 pr-3">
                        <SentimentBadge sentiment={item.sentiment} />
                      </td>
                      <td className="py-2.5 pr-3">
                        <UniquenessPill score={item.uniqueness_score} />
                      </td>
                      <td className="py-2.5 pr-3">
                        <GuardrailBadge status={item.guardrail_status} />
                      </td>
                      <td className="py-2.5 pr-3">
                        <ApprovalBadge status={item.approval_status} />
                      </td>
                      <td className="py-2.5">
                        <PublishingBadge status={item.publishing_status} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
