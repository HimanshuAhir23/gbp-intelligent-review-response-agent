import React, { useEffect, useState } from 'react';
import { Search, Star, ChevronLeft, ChevronRight } from 'lucide-react';
import { brandsApi, businessesApi, reviewsApi } from '../services/api';
import type { Brand, Business, Review } from '../types';
import { SentimentBadge } from '../components/StatusBadges';

export const ReviewsPage: React.FC = () => {
  const [reviews, setReviews] = useState<Review[]>([]);
  const [count, setCount] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState('');
  const [sentiment, setSentiment] = useState('');
  const [brandId, setBrandId] = useState('');
  const [businessId, setBusinessId] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [brands, setBrands] = useState<Brand[]>([]);
  const [businesses, setBusinesses] = useState<Business[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    brandsApi.list().then(setBrands).catch(() => {});
    businessesApi.list().then(setBusinesses).catch(() => {});
  }, []);

  const loadReviews = async () => {
    setLoading(true);
    try {
      const params: Record<string, string | number> = { page };
      if (search.trim()) params.search = search.trim();
      if (sentiment) params.review_sentiment = sentiment;
      if (brandId) params['business__brand'] = brandId;
      if (businessId) params.business = businessId;
      if (statusFilter) params.processing_status = statusFilter;
      const data = await reviewsApi.list(params);
      setReviews(data.results);
      setCount(data.count);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadReviews();
  }, [page, sentiment, brandId, businessId, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(count / 20));

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Customer Reviews</h1>
        <p className="text-sm text-slate-500">
          Browse ingested reviews, detected language, sentiment, and processing status.
        </p>
      </div>

      {/* Filter Bar */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                setPage(1);
                loadReviews();
              }
            }}
            placeholder="Search review ID, text, or reviewer..."
            className="w-full rounded-lg border border-slate-200 pl-9 pr-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
          />
        </div>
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
          value={sentiment}
          onChange={(e) => {
            setSentiment(e.target.value);
            setPage(1);
          }}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm bg-white"
        >
          <option value="">All Sentiments</option>
          <option value="Positive">Positive</option>
          <option value="Negative">Negative</option>
          <option value="Mixed">Mixed</option>
          <option value="Neutral">Neutral</option>
          <option value="Pending">Pending</option>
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
          <option value="Pending">Pending</option>
          <option value="Processed">Processed</option>
          <option value="Failed">Failed</option>
        </select>
        <button
          onClick={() => {
            setPage(1);
            loadReviews();
          }}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          Search
        </button>
      </div>

      {/* Table */}
      <div className="rounded-xl border border-slate-200 bg-white shadow-sm overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-sm text-slate-500">Loading reviews...</div>
        ) : reviews.length === 0 ? (
          <div className="p-12 text-center text-sm text-slate-500">
            No reviews found matching the current filters.
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Review ID</th>
                  <th className="px-4 py-3">Business / Brand</th>
                  <th className="px-4 py-3">Review</th>
                  <th className="px-4 py-3">Rating</th>
                  <th className="px-4 py-3">Sentiment</th>
                  <th className="px-4 py-3">Lang</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {reviews.map((r) => (
                  <tr key={r.id} className="hover:bg-slate-50 align-top">
                    <td className="px-4 py-3 font-mono text-xs text-slate-700">{r.external_review_id}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{r.business_name}</div>
                      <div className="text-xs text-slate-500">{r.brand_name}</div>
                    </td>
                    <td className="px-4 py-3 max-w-md">
                      <p className="text-slate-800 line-clamp-2">{r.review_text}</p>
                      <span className="text-xs text-slate-400">by {r.reviewer_name}</span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span className="inline-flex items-center gap-1 font-medium text-amber-600">
                        <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                        {r.star_rating}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <SentimentBadge sentiment={r.review_sentiment} />
                    </td>
                    <td className="px-4 py-3 uppercase text-xs font-medium text-slate-600">
                      {r.detected_language}
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                      {new Date(r.review_date).toLocaleDateString()}
                    </td>
                    <td className="px-4 py-3 text-xs font-medium text-slate-700">{r.processing_status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Pagination */}
        <div className="flex items-center justify-between border-t border-slate-200 px-4 py-3 text-xs text-slate-600">
          <span>
            Showing page {page} of {totalPages} ({count} total reviews)
          </span>
          <div className="flex items-center gap-2">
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
