import '@testing-library/jest-dom/vitest';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import {
  SentimentBadge,
  ApprovalBadge,
  GuardrailBadge,
  PublishingBadge,
  UniquenessPill,
} from '../components/StatusBadges';
import { UniquenessConfigPage } from '../pages/UniquenessConfigPage';
import { ApprovalsPage } from '../pages/ApprovalsPage';
import { ToastProvider } from '../components/ToastProvider';
import { approvalsApi, responsesApi, uniquenessApi } from '../services/api';
import type { GeneratedResponse } from '../types';

describe('StatusBadges', () => {
  it('renders sentiment, approval, guardrail, publishing, and uniqueness badges', () => {
    render(
      <div>
        <SentimentBadge sentiment="Mixed" />
        <ApprovalBadge status="Approved" />
        <GuardrailBadge status="Flagged" />
        <PublishingBadge status="Not Configured" />
        <UniquenessPill score={42.5} />
      </div>
    );
    expect(screen.getByText('Mixed')).toBeInTheDocument();
    expect(screen.getByText('Approved')).toBeInTheDocument();
    expect(screen.getByText('Flagged')).toBeInTheDocument();
    expect(screen.getByText('API: Not Configured')).toBeInTheDocument();
    expect(screen.getByText('42.5% Unique')).toBeInTheDocument();
  });
});

describe('UniquenessConfigPage', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('loads configuration from API and displays scoring formula', async () => {
    vi.spyOn(uniquenessApi, 'getConfig').mockResolvedValue({
      id: 1,
      similarity_threshold: 0.8,
      max_regeneration_attempts: 3,
      comparison_scope: 'brand',
      embedding_model: 'all-MiniLM-L6-v2',
      include_rejected_in_history: false,
      updated_at: '2026-12-13T00:00:00Z',
    });

    const updateSpy = vi.spyOn(uniquenessApi, 'updateConfig').mockResolvedValue({
      id: 1,
      similarity_threshold: 0.75,
      max_regeneration_attempts: 3,
      comparison_scope: 'brand',
      embedding_model: 'all-MiniLM-L6-v2',
      include_rejected_in_history: false,
      updated_at: '2026-12-13T00:00:00Z',
    });

    render(
      <ToastProvider>
        <UniquenessConfigPage />
      </ToastProvider>
    );

    await waitFor(() => {
      expect(screen.getByText('Semantic Uniqueness Configuration')).toBeInTheDocument();
    });
    expect(screen.getByText(/Uniqueness Score = \(1 - Maximum Cosine Similarity\)/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Save Configuration/i }));
    await waitFor(() => {
      expect(updateSpy).toHaveBeenCalledTimes(1);
    });
  });
});

describe('ApprovalsPage Manual Publishing Mode', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('shows Copy Approved Response and Mark as Manually Published only for Approved responses', async () => {
    const baseItem: GeneratedResponse = {
      id: 101,
      review: 1,
      external_review_id: 'REV-APPROVED-1',
      review_text: 'Great service!',
      star_rating: 5,
      reviewer_name: 'Maya',
      review_date: '2026-12-10T00:00:00Z',
      customer_intent: 'Praise',
      analysis_details: {},
      business: 1,
      business_name: 'Cafe Alpha',
      brand: 1,
      brand_name: 'Alpha Group',
      generated_response: 'Thank you Maya for visiting Cafe Alpha!',
      response_language: 'en',
      sentiment: 'Positive',
      maximum_similarity: 0.1,
      uniqueness_score: 90,
      most_similar_response: '',
      similarity_level: 'Unique',
      uniqueness_flagged: false,
      guardrail_status: 'Passed',
      approval_status: 'Approved',
      publishing_status: 'Pending',
      manual_publishing_status: 'Ready for Manual Publishing',
      manually_published_at: null,
      manually_published_by: '',
      requires_manual_review: false,
      manual_review_reason: '',
      generation_attempts: 1,
      error_details: '',
      generated_at: '2026-12-10T00:00:00Z',
      approved_at: '2026-12-10T01:00:00Z',
      published_at: null,
      guardrail_flags: [],
      approval_logs: [],
    };
    const pendingItem: GeneratedResponse = {
      ...baseItem,
      id: 102,
      external_review_id: 'REV-PENDING-2',
      approval_status: 'Pending',
      manual_publishing_status: 'Not Ready',
    };

    vi.spyOn(approvalsApi, 'pending').mockResolvedValue({ count: 1, next: null, previous: null, results: [pendingItem] });
    vi.spyOn(responsesApi, 'list').mockResolvedValue({ count: 2, next: null, previous: null, results: [baseItem, pendingItem] });
    const markSpy = vi.spyOn(responsesApi, 'markManuallyPublished').mockResolvedValue({
      ...baseItem,
      manual_publishing_status: 'Manually Published',
      manually_published_by: 'admin',
      manually_published_at: '2026-12-13T12:00:00Z',
    });

    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText: writeTextMock } });

    render(
      <ToastProvider>
        <ApprovalsPage />
      </ToastProvider>
    );

    // Switch to All Responses tab
    fireEvent.click(screen.getByRole('button', { name: /All Responses/i }));

    await waitFor(() => {
      expect(screen.getByText(/Manual Google Business Profile Publishing/)).toBeInTheDocument();
    });

    // Exactly 1 Copy Approved Response button (only for Approved item, not Pending)
    const copyBtns = screen.getAllByRole('button', { name: /Copy Approved Response/i });
    expect(copyBtns).toHaveLength(1);

    fireEvent.click(copyBtns[0]);
    await waitFor(() => {
      expect(writeTextMock).toHaveBeenCalledWith('Thank you Maya for visiting Cafe Alpha!');
      expect(screen.getByText(/Copied approved response for REV-APPROVED-1/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Mark as Manually Published/i }));
    await waitFor(() => {
      expect(markSpy).toHaveBeenCalledWith(101, expect.any(Object));
    });
  });
});
