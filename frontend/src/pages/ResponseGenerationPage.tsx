import React, { useEffect, useState } from 'react';
import { Upload, Sparkles, Play, AlertTriangle, CheckCircle2 } from 'lucide-react';
import { brandsApi, businessesApi, responsesApi, reviewsApi } from '../services/api';
import type { Brand, BulkGenerationJob, Business, GeneratedResponse, ImportBatch } from '../types';
import { useToast } from '../components/ToastProvider';
import {
  ApprovalBadge,
  GuardrailBadge,
  SentimentBadge,
  UniquenessPill,
} from '../components/StatusBadges';

export const ResponseGenerationPage: React.FC = () => {
  const { notify } = useToast();
  const [brands, setBrands] = useState<Brand[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [selectedBrand, setSelectedBrand] = useState<number | ''>('');
  const [selectedBusiness, setSelectedBusiness] = useState<number | ''>('');
  const [reviewerName, setReviewerName] = useState('');
  const [starRating, setStarRating] = useState(5);
  const [reviewText, setReviewText] = useState('');
  const [targetLanguage, setTargetLanguage] = useState('');
  const [toneOverride, setToneOverride] = useState('');
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<GeneratedResponse | null>(null);

  // Excel upload + bulk generation
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [batch, setBatch] = useState<ImportBatch | null>(null);
  const [bulkJob, setBulkJob] = useState<BulkGenerationJob | null>(null);

  useEffect(() => {
    brandsApi.list().then((data) => {
      setBrands(data);
      if (data.length > 0) setSelectedBrand(data[0].id);
    });
    businessesApi.list().then((data) => {
      setBusinesses(data);
      if (data.length > 0) setSelectedBusiness(data[0].id);
    });
  }, []);

  const filteredBusinesses = selectedBrand
    ? businesses.filter((b) => b.brand === selectedBrand)
    : businesses;

  const handleSingleGenerate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedBusiness || !reviewText.trim()) {
      notify('Please select a store and enter review text.', 'warning');
      return;
    }
    setGenerating(true);
    try {
      const resp = await responsesApi.generateSingle({
        business_id: selectedBusiness,
        reviewer_name: reviewerName || 'Anonymous',
        star_rating: starRating,
        review_text: reviewText,
        target_language: targetLanguage || undefined,
        tone_override: toneOverride || undefined,
      });
      setResult(resp);
      notify('AI response generated and verified for semantic uniqueness & guardrails.', 'success');
    } catch {
      notify('Failed to generate response.', 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleExcelUpload = async () => {
    if (!file) {
      notify('Select an .xlsx or .xls file first.', 'warning');
      return;
    }
    setUploading(true);
    try {
      const res = await reviewsApi.importExcel(file);
      setBatch(res);
      notify(`Imported ${res.valid_rows} valid reviews (${res.invalid_rows} invalid, ${res.duplicate_rows} duplicates).`, 'success');
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: string } } })?.response?.data?.error || 'Upload failed.';
      notify(msg, 'error');
    } finally {
      setUploading(false);
    }
  };

  const handleBulkGenerate = async () => {
    try {
      const payload = batch ? { batch_id: batch.id } : {};
      const job = await responsesApi.bulkGenerate(payload);
      setBulkJob(job);
      notify(`Bulk generation job #${job.id} started (${job.total_reviews} reviews).`, 'info');
    } catch {
      notify('No pending reviews found or bulk job failed to start.', 'warning');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Response Generation</h1>
        <p className="text-sm text-slate-500">
          Generate contextual replies for a single review or upload an Excel batch for bulk processing.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Single Review Form */}
        <form
          onSubmit={handleSingleGenerate}
          className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4"
        >
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-indigo-600" />
            Single Review Input
          </h2>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Brand</label>
              <select
                value={selectedBrand}
                onChange={(e) => {
                  const val = e.target.value ? Number(e.target.value) : '';
                  setSelectedBrand(val);
                  const firstBiz = businesses.find((b) => b.brand === val);
                  setSelectedBusiness(firstBiz ? firstBiz.id : '');
                }}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                <option value="">All Brands</option>
                {brands.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.brand_name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Business / Store</label>
              <select
                value={selectedBusiness}
                onChange={(e) => setSelectedBusiness(e.target.value ? Number(e.target.value) : '')}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                <option value="">Select Store...</option>
                {filteredBusinesses.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.business_name}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Reviewer Name</label>
              <input
                type="text"
                value={reviewerName}
                onChange={(e) => setReviewerName(e.target.value)}
                placeholder="Optional"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Star Rating</label>
              <select
                value={starRating}
                onChange={(e) => setStarRating(Number(e.target.value))}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                {[5, 4, 3, 2, 1].map((n) => (
                  <option key={n} value={n}>
                    {n} Stars
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-600 mb-1">Response Language</label>
              <select
                value={targetLanguage}
                onChange={(e) => setTargetLanguage(e.target.value)}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
              >
                <option value="">Auto / Brand Default</option>
                <option value="en">English (en)</option>
                <option value="hi">Hindi (hi)</option>
                <option value="ta">Tamil (ta)</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Brand Tone Override</label>
            <select
              value={toneOverride}
              onChange={(e) => setToneOverride(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
            >
              <option value="">Use Brand Default Tone</option>
              {['Professional', 'Friendly', 'Premium', 'Warm', 'Formal', 'Casual', 'Empathetic'].map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-600 mb-1">Customer Review Text</label>
            <textarea
              rows={4}
              value={reviewText}
              onChange={(e) => setReviewText(e.target.value)}
              placeholder="Paste or type the customer review..."
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={generating}
            className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {generating ? 'Analyzing & Verifying Uniqueness...' : 'Generate Intelligent Response'}
          </button>
        </form>

        {/* Excel Bulk Upload */}
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Upload className="h-4 w-4 text-indigo-600" />
            Excel Bulk Upload & Processing
          </h2>
          <p className="text-xs text-slate-500">
            Upload <code>.xlsx</code> or <code>.xls</code> with columns: Review ID, GBP Location ID,
            Business Name, Brand Name, Business Category, Review Text, Star Rating, Reviewer Name, Review Date.
          </p>

          <div className="rounded-lg border-2 border-dashed border-slate-200 p-6 text-center">
            <input
              type="file"
              accept=".xlsx,.xls"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="block w-full text-sm text-slate-500 file:mr-4 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-4 file:py-2 file:text-sm file:font-medium file:text-indigo-700 hover:file:bg-indigo-100"
            />
          </div>

          <div className="flex flex-wrap gap-3">
            <button
              onClick={handleExcelUpload}
              disabled={uploading || !file}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-40"
            >
              <Upload className="h-4 w-4" />
              {uploading ? 'Validating & Importing...' : 'Upload & Validate Excel'}
            </button>
            <button
              onClick={handleBulkGenerate}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
            >
              <Play className="h-4 w-4" />
              Run Bulk AI Generation
            </button>
          </div>

          {batch && (
            <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs space-y-1.5">
              <div className="font-semibold text-slate-800">
                Batch #{batch.id}: {batch.filename} ({batch.status})
              </div>
              <div className="flex gap-4 text-slate-600">
                <span>Total: {batch.total_rows}</span>
                <span className="text-emerald-700 font-medium">Valid: {batch.valid_rows}</span>
                <span className="text-rose-700 font-medium">Invalid: {batch.invalid_rows}</span>
                <span className="text-amber-700 font-medium">Duplicates: {batch.duplicate_rows}</span>
              </div>
              {batch.error_report.length > 0 && (
                <div className="mt-2 max-h-28 overflow-y-auto text-rose-700 space-y-1">
                  {batch.error_report.map((err, i) => (
                    <div key={i}>
                      Row {err.row} ({err.review_id || 'N/A'}): {err.messages.join(' ')}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {bulkJob && (
            <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-4 text-xs text-indigo-900">
              Bulk Job #{bulkJob.id} — Status: <strong>{bulkJob.status}</strong> ({bulkJob.processed_count}/
              {bulkJob.total_reviews} processed, {bulkJob.success_count} succeeded, {bulkJob.failed_count} failed)
            </div>
          )}
        </div>
      </div>

      {/* Generated Result Preview Card */}
      {result && (
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
            <div>
              <h3 className="text-base font-semibold text-slate-900">
                Generated Response — {result.external_review_id} ({result.business_name})
              </h3>
              <p className="text-xs text-slate-500">
                Attempts: {result.generation_attempts} • Language: {result.response_language.toUpperCase()}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <SentimentBadge sentiment={result.sentiment} />
              <UniquenessPill score={result.uniqueness_score} flagged={result.uniqueness_flagged} />
              <GuardrailBadge status={result.guardrail_status} />
              <ApprovalBadge status={result.approval_status} />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            <div className="rounded-lg bg-slate-50 p-4">
              <div className="text-xs font-semibold uppercase text-slate-500 mb-1">Original Review</div>
              <p className="text-sm text-slate-800">{result.review_text}</p>
            </div>
            <div className="rounded-lg bg-indigo-50/50 border border-indigo-100 p-4">
              <div className="text-xs font-semibold uppercase text-indigo-700 mb-1">AI Generated Response</div>
              <p className="text-sm text-slate-900">{result.generated_response}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-4 text-xs text-slate-600 pt-2">
            <span>
              Max Semantic Similarity: <strong>{(result.maximum_similarity * 100).toFixed(1)}%</strong> (
              {result.similarity_level})
            </span>
            {result.requires_manual_review ? (
              <span className="inline-flex items-center gap-1 text-amber-700 font-medium">
                <AlertTriangle className="h-3.5 w-3.5" />
                Manual review required: {result.manual_review_reason}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 text-emerald-700 font-medium">
                <CheckCircle2 className="h-3.5 w-3.5" />
                Passed automated uniqueness & guardrail checks
              </span>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
