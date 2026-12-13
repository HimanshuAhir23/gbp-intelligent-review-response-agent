import React, { useEffect, useState } from 'react';
import { History, ChevronLeft, ChevronRight, Copy } from 'lucide-react';
import { brandsApi, businessesApi, responsesApi } from '../services/api';
import type { Brand, Business, ResponseHistoryItem } from '../types';
import { useToast } from '../components/ToastProvider';
import { ManualPublishingBadge } from '../components/StatusBadges';

export const HistoryPage: React.FC = () => {
  const { notify } = useToast();
  const [items, setItems] = useState<ResponseHistoryItem[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [brandId, setBrandId] = useState('');
  const [businessId, setBusinessId] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    brandsApi.list().then(setBrands).catch(() => {});
    businessesApi.list().then(setBusinesses).catch(() => {});
  }, []);

  const loadHistory = async () => {
    setLoading(true);
    try {
      const params: Record<string, string | number> = { page };
      if (brandId) params.brand = brandId;
      if (businessId) params.business = businessId;
      if (statusFilter) params.response_status = statusFilter;
      const data = await responsesApi.history(params);
      setItems(data.results);
      setCount(data.count);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
  }, [page, brandId, businessId, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(count / 20));

  const handleCopyApproved = async (h: ResponseHistoryItem) => {
    if (h.approval_status !== 'Approved') {
      notify('Only approved responses can be copied.', 'warning');
      return;
    }
    await navigator.clipboard.writeText(h.generated_response);
    notify(`Copied approved response for ${h.external_review_id} (${h.business_name} — ${h.brand_name}).`, 'success');
  };

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <History className="h-6 w-6 text-indigo-600" />
          Response History
        </h1>
        <p className="text-sm text-slate-500">
          Persistent store-level and brand-level response archive used for semantic uniqueness verification.
        </p>
      </div>

      <div className="flex flex-wrap gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <select
          value={brandId}
          onChange={(e) => {
            setBrandId(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Brands</option>
          {brands.map((b) => (
            <option key={b.id} value={b.id}>
              {b.brand_name}
            </option>
          ))}
        </select>
        <select
          value={businessId}
          onChange={(e) => {
            setBusinessId(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Stores</option>
          {businesses.map((b) => (
            <option key={b.id} value={b.id}>
              {b.business_name}
            </option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => {
            setStatusFilter(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Statuses</option>
          <option value="Generated">Generated</option>
          <option value="Edited">Edited</option>
          <option value="Approved">Approved</option>
          <option value="Rejected">Rejected</option>
          <option value="Published">Published</option>
        </select>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading response history...</div>
        ) : items.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-500">No historical responses recorded yet.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Review ID</th>
                  <th className="px-4 py-3">Brand / Store</th>
                  <th className="px-4 py-3">Response Text</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Manual Publishing</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((h) => (
                  <tr key={h.id} className="hover:bg-slate-50 align-top">
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">{h.external_review_id}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{h.business_name}</div>
                      <div className="text-xs text-slate-500">{h.brand_name}</div>
                    </td>
                    <td className="px-4 py-3 max-w-xl text-slate-800">{h.generated_response}</td>
                    <td className="px-4 py-3">
                      <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                        {h.response_status}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <ManualPublishingBadge status={h.manual_publishing_status} />
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(h.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3">
                      {h.approval_status === 'Approved' && (
                        <button
                          onClick={() => handleCopyApproved(h)}
                          className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-2.5 py-1 text-xs font-medium text-white hover:bg-slate-800 whitespace-nowrap"
                        >
                          <Copy className="h-3 w-3" /> Copy Approved Response
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-600">
          <span>
            Page {page} of {totalPages} ({count} historical records)
          </span>
          <div className="flex gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => p - 1)}
              className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" /> Prev
            </button>
            <button
              disabled={page >= totalPages}
              onClick={() => setPage((p) => p + 1)}
              className="inline-flex items-center gap-1 rounded border border-slate-200 px-2.5 py-1 disabled:opacity-40"
            >
              Next <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
