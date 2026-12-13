import React from 'react';

const badgeBase = 'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium';

export const SentimentBadge: React.FC<{ sentiment: string }> = ({ sentiment }) => {
  const colors: Record<string, string> = {
    Positive: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20',
    Negative: 'bg-rose-50 text-rose-700 ring-1 ring-rose-600/20',
    Mixed: 'bg-amber-50 text-amber-700 ring-1 ring-amber-600/20',
    Neutral: 'bg-slate-100 text-slate-700 ring-1 ring-slate-500/20',
    Pending: 'bg-slate-100 text-slate-500',
  };
  return <span className={`${badgeBase} ${colors[sentiment] || colors.Neutral}`}>{sentiment}</span>;
};

export const ApprovalBadge: React.FC<{ status: string }> = ({ status }) => {
  const colors: Record<string, string> = {
    Approved: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20',
    Rejected: 'bg-rose-50 text-rose-700 ring-1 ring-rose-600/20',
    Pending: 'bg-amber-50 text-amber-700 ring-1 ring-amber-600/20',
  };
  return <span className={`${badgeBase} ${colors[status] || colors.Pending}`}>{status}</span>;
};

export const GuardrailBadge: React.FC<{ status: string }> = ({ status }) => {
  const colors: Record<string, string> = {
    Passed: 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20',
    Flagged: 'bg-amber-50 text-amber-700 ring-1 ring-amber-600/20',
    Blocked: 'bg-rose-50 text-rose-700 ring-1 ring-rose-600/20',
  };
  return <span className={`${badgeBase} ${colors[status] || colors.Passed}`}>{status}</span>;
};

export const PublishingBadge: React.FC<{ status: string }> = ({ status }) => {
  const colors: Record<string, string> = {
    Published: 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-600/20',
    Pending: 'bg-slate-100 text-slate-700',
    'Not Configured': 'bg-slate-100 text-slate-600 ring-1 ring-slate-400/30',
    Failed: 'bg-rose-50 text-rose-700 ring-1 ring-rose-600/20',
  };
  return <span className={`${badgeBase} ${colors[status] || colors.Pending}`}>API: {status}</span>;
};

export const ManualPublishingBadge: React.FC<{ status: string }> = ({ status }) => {
  const colors: Record<string, string> = {
    'Manually Published': 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20',
    'Ready for Manual Publishing': 'bg-indigo-50 text-indigo-700 ring-1 ring-indigo-600/20',
    'Not Ready': 'bg-slate-100 text-slate-500',
  };
  const label = status === 'Manually Published' ? 'Manually Published (User Confirmed)' : status;
  return <span className={`${badgeBase} ${colors[status] || colors['Not Ready']}`}>{label}</span>;
};

export const UniquenessPill: React.FC<{ score: number; flagged?: boolean }> = ({ score, flagged }) => {
  const color = flagged
    ? 'bg-rose-50 text-rose-700 ring-1 ring-rose-600/20'
    : score >= 35
    ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-600/20'
    : 'bg-amber-50 text-amber-700 ring-1 ring-amber-600/20';
  return <span className={`${badgeBase} ${color}`}>{score.toFixed(1)}% Unique</span>;
};
