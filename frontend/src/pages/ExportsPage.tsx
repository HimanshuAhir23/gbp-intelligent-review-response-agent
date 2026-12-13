import React, { useEffect, useState } from 'react';
import { FileSpreadsheet, Download } from 'lucide-react';
import { brandsApi, businessesApi, exportsApi, responsesApi } from '../services/api';
import type { Brand, BulkGenerationJob, Business } from '../types';

export const ExportsPage: React.FC = () => {
  const [brands, setBrands] = useState<Brand[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [jobs, setJobs] = useState<BulkGenerationJob[]>([]);
  const [brandId, setBrandId] = useState('');
  const [businessId, setBusinessId] = useState('');
  const [approvalStatus, setApprovalStatus] = useState('');

  useEffect(() => {
    brandsApi.list().then(setBrands).catch(() => {});
    businessesApi.list().then(setBusinesses).catch(() => {});
    responsesApi.listBulkJobs().then(setJobs).catch(() => {});
  }, []);

  const params: Record<string, string> = {};
  if (brandId) params.brand = brandId;
  if (businessId) params.business = businessId;
  if (approvalStatus) params.approval_status = approvalStatus;

  const downloadHref = exportsApi.downloadUrl(params);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <FileSpreadsheet className="h-6 w-6 text-indigo-600" />
          Excel Exports & Bulk Processing Summary
        </h1>
        <p className="text-sm text-slate-500">
          Download standardized Excel reports containing Review ID, Business Name, Sentiment, Generated
          Response, Uniqueness Score, Language, Guardrail Status, Approval Status, Publishing Status,
          Published Date, and Error Details.
        </p>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <select
            value={brandId}
            onChange={(e) => setBrandId(e.target.value)}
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
            onChange={(e) => setBusinessId(e.target.value)}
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
            value={approvalStatus}
            onChange={(e) => setApprovalStatus(e.target.value)}
            className="rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
          >
            <option value="">All Approval Statuses</option>
            <option value="Pending">Pending</option>
            <option value="Approved">Approved</option>
            <option value="Rejected">Rejected</option>
          </select>
        </div>

        <a
          href={downloadHref}
          className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-emerald-700"
        >
          <Download className="h-4 w-4" />
          Download Excel Report (.xlsx)
        </a>
      </div>

      <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <h2 className="text-base font-semibold text-slate-900 mb-3">Recent Bulk Processing Jobs</h2>
        {jobs.length === 0 ? (
          <p className="text-sm text-slate-500">No bulk generation jobs executed yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <tr>
                  <th className="pb-2 pr-4">Job ID</th>
                  <th className="pb-2 pr-4">Status</th>
                  <th className="pb-2 pr-4">Total</th>
                  <th className="pb-2 pr-4">Succeeded</th>
                  <th className="pb-2 pr-4">Failed</th>
                  <th className="pb-2">Created</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {jobs.map((j) => (
                  <tr key={j.id}>
                    <td className="py-2 pr-4 font-mono text-xs">#{j.id}</td>
                    <td className="py-2 pr-4 font-medium">{j.status}</td>
                    <td className="py-2 pr-4">{j.total_reviews}</td>
                    <td className="py-2 pr-4 text-emerald-700">{j.success_count}</td>
                    <td className="py-2 pr-4 text-rose-700">{j.failed_count}</td>
                    <td className="py-2 text-xs text-slate-500">
                      {new Date(j.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};
