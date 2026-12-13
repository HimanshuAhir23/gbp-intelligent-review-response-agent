import React, { useEffect, useState } from 'react';
import {
  Check,
  X,
  Edit3,
  RefreshCw,
  Send,
  Copy,
  AlertTriangle,
  Save,
} from 'lucide-react';
import { approvalsApi, responsesApi } from '../services/api';
import type { GeneratedResponse } from '../types';
import { useToast } from '../components/ToastProvider';
import {
  ApprovalBadge,
  GuardrailBadge,
  ManualPublishingBadge,
  PublishingBadge,
  SentimentBadge,
  UniquenessPill,
} from '../components/StatusBadges';

export const ApprovalsPage: React.FC = () => {
  const { notify } = useToast();
  const [items, setItems] = useState<GeneratedResponse[]>([]);
  const [tab, setTab] = useState<'pending' | 'all'>('pending');
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editText, setEditText] = useState('');
  const [comments, setComments] = useState<Record<number, string>>({});

  const loadData = async () => {
    setLoading(true);
    try {
      const data = tab === 'pending' ? await approvalsApi.pending() : await responsesApi.list();
      setItems(data.results);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [tab]);

  const handleApprove = async (id: number) => {
    try {
      await responsesApi.approve(id, { action_by: 'reviewer', comments: comments[id] || '' });
      notify('Response approved and logged.', 'success');
      loadData();
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error || 'Cannot approve.';
      notify(msg, 'error');
    }
  };

  const handleReject = async (id: number) => {
    try {
      await responsesApi.reject(id, { action_by: 'reviewer', comments: comments[id] || 'Rejected by reviewer' });
      notify('Response rejected and logged.', 'info');
      loadData();
    } catch {
      notify('Failed to reject response.', 'error');
    }
  };

  const handleRegenerate = async (id: number) => {
    try {
      await responsesApi.regenerate(id, { action_by: 'reviewer', comments: comments[id] || '' });
      notify('Generated a fresh response and preserved previous history.', 'success');
      loadData();
    } catch {
      notify('Regeneration failed.', 'error');
    }
  };

  const handleSaveEdit = async (id: number) => {
    try {
      await responsesApi.edit(id, {
        generated_response: editText,
        action_by: 'reviewer',
        comments: comments[id] || 'Manual edit',
      });
      setEditingId(null);
      notify('Edit saved; semantic uniqueness & guardrails recalculated.', 'success');
      loadData();
    } catch {
      notify('Failed to save edit.', 'error');
    }
  };

  const handlePublish = async (id: number) => {
    try {
      const res = await responsesApi.publish(id);
      notify(res.message, res.published ? 'success' : 'warning');
      loadData();
    } catch (err: unknown) {
      const data = (err as { response?: { data?: { message?: string; error?: string } } })?.response?.data;
      notify(data?.message || data?.error || 'Publishing unavailable.', 'warning');
      loadData();
    }
  };

  const handleCopyApproved = async (item: GeneratedResponse) => {
    if (item.approval_status !== 'Approved') {
      notify('Only approved responses can be copied for publishing.', 'warning');
      return;
    }
    await navigator.clipboard.writeText(item.generated_response);
    notify(
      `Copied approved response for ${item.external_review_id} (${item.business_name} — ${item.brand_name}).`,
      'success'
    );
  };

  const handleMarkManuallyPublished = async (item: GeneratedResponse) => {
    try {
      await responsesApi.markManuallyPublished(item.id, {
        comments: comments[item.id] || 'Confirmed manually published on Google Business Profile.',
      });
      notify(
        `Marked ${item.external_review_id} (${item.business_name}) as Manually Published (User Confirmed).`,
        'success'
      );
      loadData();
    } catch (err: unknown) {
      const msg =
        (err as { response?: { data?: { error?: string } } })?.response?.data?.error ||
        'Unable to confirm manual publishing.';
      notify(msg, 'error');
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Approval Management</h1>
          <p className="text-sm text-slate-500">
            Review AI-generated responses, inspect guardrails and similarity, edit, approve, reject, or publish.
          </p>
        </div>
        <div className="inline-flex rounded-lg border border-slate-200 bg-white p-1">
          <button
            onClick={() => setTab('pending')}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === 'pending' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Pending Queue
          </button>
          <button
            onClick={() => setTab('all')}
            className={`rounded-md px-3 py-1.5 text-xs font-medium ${
              tab === 'all' ? 'bg-indigo-600 text-white' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            All Responses
          </button>
        </div>
      </div>

      {loading ? (
        <div className="p-8 text-center text-sm text-slate-500">Loading approval queue...</div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-12 text-center text-sm text-slate-500">
          No responses in this view.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((item) => (
            <div key={item.id} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div>
                  <span className="font-mono text-xs text-slate-500 mr-2">{item.external_review_id}</span>
                  <span className="font-semibold text-slate-900">{item.business_name}</span>
                  <span className="text-xs text-slate-500 ml-2">({item.brand_name}) • {item.star_rating}★</span>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <SentimentBadge sentiment={item.sentiment} />
                  <UniquenessPill score={item.uniqueness_score} flagged={item.uniqueness_flagged} />
                  <GuardrailBadge status={item.guardrail_status} />
                  <ApprovalBadge status={item.approval_status} />
                  <ManualPublishingBadge status={item.manual_publishing_status} />
                  <PublishingBadge status={item.publishing_status} />
                </div>
              </div>

              {item.guardrail_flags.length > 0 && (
                <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900 space-y-1">
                  <div className="font-semibold flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                    Guardrail Warnings (Manual Review Required)
                  </div>
                  {item.guardrail_flags.map((f) => (
                    <div key={f.id}>
                      <strong>[{f.severity}] {f.flag_category}:</strong> {f.explanation}
                    </div>
                  ))}
                </div>
              )}

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                <div className="rounded-lg bg-slate-50 p-3.5 text-sm">
                  <div className="text-xs font-semibold uppercase text-slate-500 mb-1">Customer Review</div>
                  <p className="text-slate-800">{item.review_text}</p>
                </div>
                <div className="rounded-lg border border-indigo-100 bg-indigo-50/40 p-3.5 text-sm">
                  <div className="text-xs font-semibold uppercase text-indigo-700 mb-1">AI Response</div>
                  {editingId === item.id ? (
                    <div className="space-y-2">
                      <textarea
                        rows={4}
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                        className="w-full rounded-lg border border-indigo-300 bg-white p-2 text-sm"
                      />
                      <div className="flex gap-2">
                        <button
                          onClick={() => handleSaveEdit(item.id)}
                          className="inline-flex items-center gap-1 rounded bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white"
                        >
                          <Save className="h-3.5 w-3.5" /> Save & Recheck Similarity
                        </button>
                        <button
                          onClick={() => setEditingId(null)}
                          className="rounded border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-600"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <p className="text-slate-900">{item.generated_response}</p>
                  )}
                </div>
              </div>

              {item.most_similar_response && (
                <div className="text-xs text-slate-500">
                  Max similarity: <strong>{(item.maximum_similarity * 100).toFixed(1)}%</strong> ({item.similarity_level})
                </div>
              )}

              {item.error_details && (
                <div className="text-xs text-rose-700 bg-rose-50 rounded p-2">{item.error_details}</div>
              )}

              {item.approval_status === 'Approved' && (
                <div className="rounded-lg border border-indigo-200 bg-indigo-50/70 p-4 space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="text-xs font-semibold text-indigo-900">
                      Manual Google Business Profile Publishing — {item.external_review_id} ({item.business_name} • {item.brand_name})
                    </div>
                    {item.manual_publishing_status === 'Manually Published' && item.manually_published_at && (
                      <span className="text-xs text-emerald-700 font-medium">
                        Confirmed by {item.manually_published_by} on{' '}
                        {new Date(item.manually_published_at).toLocaleString()} (Not verified by Google API)
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-indigo-800">
                    Copy this response and paste it into the corresponding Google Business Profile review. After
                    successfully publishing it on Google, return here and confirm.
                  </p>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      onClick={() => handleCopyApproved(item)}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
                    >
                      <Copy className="h-3.5 w-3.5" /> Copy Approved Response
                    </button>
                    <button
                      onClick={() => handleMarkManuallyPublished(item)}
                      disabled={item.manual_publishing_status === 'Manually Published'}
                      className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-40"
                    >
                      <Check className="h-3.5 w-3.5" />
                      {item.manual_publishing_status === 'Manually Published'
                        ? 'Manually Published (Confirmed)'
                        : 'Mark as Manually Published'}
                    </button>
                  </div>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-slate-100">
                <input
                  type="text"
                  placeholder="Reviewer comment (optional)..."
                  value={comments[item.id] || ''}
                  onChange={(e) => setComments((prev) => ({ ...prev, [item.id]: e.target.value }))}
                  className="flex-1 min-w-[200px] rounded-lg border border-slate-200 px-3 py-1.5 text-xs"
                />
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => {
                      setEditingId(item.id);
                      setEditText(item.generated_response);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <Edit3 className="h-3.5 w-3.5" /> Edit
                  </button>
                  <button
                    onClick={() => handleRegenerate(item.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Regenerate
                  </button>
                  <button
                    onClick={() => handleApprove(item.id)}
                    disabled={item.approval_status === 'Approved'}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-700 disabled:opacity-40"
                  >
                    <Check className="h-3.5 w-3.5" /> Approve
                  </button>
                  <button
                    onClick={() => handleReject(item.id)}
                    disabled={item.approval_status === 'Rejected'}
                    className="inline-flex items-center gap-1 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-700 disabled:opacity-40"
                  >
                    <X className="h-3.5 w-3.5" /> Reject
                  </button>
                  <button
                    onClick={() => handlePublish(item.id)}
                    disabled={item.approval_status !== 'Approved'}
                    className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-700 disabled:opacity-40"
                  >
                    <Send className="h-3.5 w-3.5" /> Publish (API)
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
