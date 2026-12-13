import React, { useEffect, useState } from 'react';
import { Building2, Plus, Store } from 'lucide-react';
import { brandsApi, businessesApi } from '../services/api';
import type { Brand, Business } from '../types';
import { useToast } from '../components/ToastProvider';

export const BrandsPage: React.FC = () => {
  const { notify } = useToast();
  const [brands, setBrands] = useState<Brand[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);

  // New brand form
  const [brandName, setBrandName] = useState('');
  const [tone, setTone] = useState('Professional');
  const [guidelines, setGuidelines] = useState('');
  const [preferredLang, setPreferredLang] = useState('en');
  const [prohibitedText, setProhibitedText] = useState('');

  // New business form
  const [bizBrand, setBizBrand] = useState<number | ''>('');
  const [bizName, setBizName] = useState('');
  const [bizCategory, setBizCategory] = useState('');
  const [bizLocation, setBizLocation] = useState('');
  const [gbpLocId, setGbpLocId] = useState('');

  const loadAll = async () => {
    const [bList, sList] = await Promise.all([brandsApi.list(), businessesApi.list()]);
    setBrands(bList);
    setBusinesses(sList);
    if (bList.length > 0 && !bizBrand) setBizBrand(bList[0].id);
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleCreateBrand = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!brandName.trim()) return;
    try {
      await brandsApi.create({
        brand_name: brandName.trim(),
        communication_tone: tone,
        brand_guidelines: guidelines,
        preferred_language: preferredLang,
        prohibited_phrases: prohibitedText
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
      });
      setBrandName('');
      setGuidelines('');
      setProhibitedText('');
      notify('Brand created.', 'success');
      loadAll();
    } catch {
      notify('Failed to create brand (check duplicate name).', 'error');
    }
  };

  const handleCreateBusiness = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!bizBrand || !bizName.trim() || !gbpLocId.trim()) return;
    try {
      await businessesApi.create({
        brand: Number(bizBrand),
        business_name: bizName.trim(),
        business_category: bizCategory.trim(),
        location: bizLocation.trim(),
        gbp_location_id: gbpLocId.trim(),
      });
      setBizName('');
      setBizCategory('');
      setBizLocation('');
      setGbpLocId('');
      notify('Store / Business created.', 'success');
      loadAll();
    } catch {
      notify('Failed to create store (check duplicate GBP Location ID).', 'error');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Brand & Store Configuration</h1>
        <p className="text-sm text-slate-500">
          Configure parent brand tone, guidelines, prohibited phrases, and associated store locations.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <form onSubmit={handleCreateBrand} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Building2 className="h-4 w-4 text-indigo-600" /> Add Brand
          </h2>
          <input
            type="text"
            placeholder="Brand Name"
            value={brandName}
            onChange={(e) => setBrandName(e.target.value)}
            required
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
          />
          <div className="grid grid-cols-2 gap-3">
            <select
              value={tone}
              onChange={(e) => setTone(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
            >
              {['Professional', 'Friendly', 'Premium', 'Warm', 'Formal', 'Casual', 'Empathetic'].map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
            <select
              value={preferredLang}
              onChange={(e) => setPreferredLang(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
            >
              <option value="en">English (en)</option>
              <option value="hi">Hindi (hi)</option>
              <option value="ta">Tamil (ta)</option>
            </select>
          </div>
          <textarea
            rows={3}
            placeholder="Brand communication guidelines..."
            value={guidelines}
            onChange={(e) => setGuidelines(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
          />
          <input
            type="text"
            placeholder="Prohibited phrases (comma-separated)"
            value={prohibitedText}
            onChange={(e) => setProhibitedText(e.target.value)}
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" /> Create Brand
          </button>
        </form>

        <form onSubmit={handleCreateBusiness} className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="text-base font-semibold text-slate-900 flex items-center gap-2">
            <Store className="h-4 w-4 text-indigo-600" /> Add Store Location
          </h2>
          <select
            value={bizBrand}
            onChange={(e) => setBizBrand(e.target.value ? Number(e.target.value) : '')}
            required
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
          >
            <option value="">Select Parent Brand...</option>
            {brands.map((b) => (
              <option key={b.id} value={b.id}>
                {b.brand_name}
              </option>
            ))}
          </select>
          <input
            type="text"
            placeholder="Store / Business Name"
            value={bizName}
            onChange={(e) => setBizName(e.target.value)}
            required
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
          />
          <div className="grid grid-cols-2 gap-3">
            <input
              type="text"
              placeholder="Category (e.g. Restaurant)"
              value={bizCategory}
              onChange={(e) => setBizCategory(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder="Location (e.g. Mumbai)"
              value={bizLocation}
              onChange={(e) => setBizLocation(e.target.value)}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
          </div>
          <input
            type="text"
            placeholder="GBP Location ID (e.g. locations/12345)"
            value={gbpLocId}
            onChange={(e) => setGbpLocId(e.target.value)}
            required
            className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            <Plus className="h-4 w-4" /> Create Store
          </button>
        </form>
      </div>

      {/* Existing Brands & Stores */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Configured Brands ({brands.length})</h3>
          <div className="space-y-3">
            {brands.map((b) => (
              <div key={b.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm">
                <div className="flex justify-between font-semibold text-slate-900">
                  <span>{b.brand_name}</span>
                  <span className="text-xs font-medium text-indigo-600">{b.communication_tone} • {b.preferred_language}</span>
                </div>
                {b.brand_guidelines && <p className="mt-1 text-xs text-slate-600">{b.brand_guidelines}</p>}
                {b.prohibited_phrases.length > 0 && (
                  <p className="mt-1 text-xs text-rose-600">Prohibited: {b.prohibited_phrases.join(', ')}</p>
                )}
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Associated Stores ({businesses.length})</h3>
          <div className="space-y-3">
            {businesses.map((s) => (
              <div key={s.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-sm">
                <div className="flex justify-between font-semibold text-slate-900">
                  <span>{s.business_name}</span>
                  <span className="text-xs text-slate-500">{s.brand_name}</span>
                </div>
                <div className="text-xs text-slate-600 mt-0.5">
                  {s.business_category || 'General'} • {s.location || 'N/A'} • <code>{s.gbp_location_id}</code>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
