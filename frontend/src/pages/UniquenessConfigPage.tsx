import React, { useEffect, useState } from 'react';
import { Sliders, Save, Info } from 'lucide-react';
import { uniquenessApi } from '../services/api';
import type { UniquenessConfig } from '../types';
import { useToast } from '../components/ToastProvider';

export const UniquenessConfigPage: React.FC = () => {
  const { notify } = useToast();
  const [config, setConfig] = useState<UniquenessConfig | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    uniquenessApi.getConfig().then(setConfig).catch(() => notify('Failed to load uniqueness config.', 'error'));
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setSaving(true);
    try {
      const updated = await uniquenessApi.updateConfig({
        similarity_threshold: config.similarity_threshold,
        max_regeneration_attempts: config.max_regeneration_attempts,
        comparison_scope: config.comparison_scope,
        embedding_model: config.embedding_model,
        include_rejected_in_history: config.include_rejected_in_history,
      });
      setConfig(updated);
      notify('Uniqueness Engine configuration saved.', 'success');
    } catch {
      notify('Invalid configuration values.', 'error');
    } finally {
      setSaving(false);
    }
  };

  if (!config) return <div className="p-8 text-sm text-slate-500">Loading configuration...</div>;

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900 flex items-center gap-2">
          <Sliders className="h-6 w-6 text-indigo-600" />
          Semantic Uniqueness Configuration
        </h1>
        <p className="text-sm text-slate-500">
          Control cosine similarity thresholds, regeneration limits, and store/brand comparison scope.
        </p>
      </div>

      <div className="rounded-xl border border-indigo-200 bg-indigo-50 p-4 text-sm text-indigo-900 flex gap-3">
        <Info className="h-5 w-5 text-indigo-600 shrink-0 mt-0.5" />
        <div>
          <div className="font-semibold">What the Uniqueness Score Represents</div>
          <p className="text-xs mt-1 text-indigo-800">
            <code>Uniqueness Score = (1 - Maximum Cosine Similarity) × 100</code>. It measures semantic
            distinctness against historical responses using dense Sentence Transformer embeddings—not general
            writing quality. Any candidate exceeding the similarity threshold triggers automatic regeneration.
          </p>
        </div>
      </div>

      <form onSubmit={handleSave} className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm space-y-4">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Similarity Threshold (0.10 – 0.99)
            </label>
            <input
              type="number"
              step="0.01"
              min="0.10"
              max="0.99"
              value={config.similarity_threshold}
              onChange={(e) => setConfig({ ...config, similarity_threshold: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">
              Max Regeneration Attempts (1 – 10)
            </label>
            <input
              type="number"
              min="1"
              max="10"
              value={config.max_regeneration_attempts}
              onChange={(e) => setConfig({ ...config, max_regeneration_attempts: Number(e.target.value) })}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Comparison Scope</label>
            <select
              value={config.comparison_scope}
              onChange={(e) => setConfig({ ...config, comparison_scope: e.target.value as 'store' | 'brand' })}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
            >
              <option value="brand">Brand Level (Across All Stores Under Brand)</option>
              <option value="store">Store Level (Individual Location Only)</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700 mb-1">Embedding Model</label>
            <input
              type="text"
              value={config.embedding_model}
              onChange={(e) => setConfig({ ...config, embedding_model: e.target.value })}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm font-mono"
            />
          </div>
        </div>

        <label className="flex items-center gap-2 text-sm text-slate-700">
          <input
            type="checkbox"
            checked={config.include_rejected_in_history}
            onChange={(e) => setConfig({ ...config, include_rejected_in_history: e.target.checked })}
            className="rounded border-slate-300"
          />
          Include rejected historical responses in similarity comparisons
        </label>

        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 disabled:opacity-50"
        >
          <Save className="h-4 w-4" />
          {saving ? 'Saving...' : 'Save Configuration'}
        </button>
      </form>
    </div>
  );
};
