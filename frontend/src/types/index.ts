export interface Brand {
  id: number;
  brand_name: string;
  communication_tone: string;
  brand_guidelines: string;
  preferred_language: string;
  vocabulary_preferences: string[];
  prohibited_phrases: string[];
  business_count: number;
  created_at: string;
  updated_at: string;
}

export interface Business {
  id: number;
  brand: number;
  brand_name: string;
  business_name: string;
  business_category: string;
  location: string;
  gbp_location_id: string;
  description: string;
  created_at: string;
  updated_at: string;
}

export interface Review {
  id: number;
  external_review_id: string;
  business: number;
  business_name: string;
  brand_id: number;
  brand_name: string;
  reviewer_name: string;
  review_text: string;
  star_rating: number;
  review_date: string;
  detected_language: string;
  review_sentiment: 'Pending' | 'Positive' | 'Negative' | 'Neutral' | 'Mixed';
  customer_intent: string;
  analysis_details: Record<string, unknown>;
  processing_status: 'Pending' | 'Processed' | 'Failed';
  latest_response_id: number | null;
  created_at: string;
}

export interface GuardrailFlag {
  id: number;
  flag_category: string;
  severity: 'Low' | 'Medium' | 'High' | 'Critical';
  explanation: string;
  requires_manual_approval: boolean;
  created_at: string;
}

export interface ApprovalLog {
  id: number;
  action: 'Approved' | 'Rejected' | 'Edited' | 'Regenerated';
  action_by: string;
  comments: string;
  previous_response_text: string;
  action_date: string;
}

export interface GeneratedResponse {
  id: number;
  review: number;
  external_review_id: string;
  review_text: string;
  star_rating: number;
  reviewer_name: string;
  review_date: string;
  customer_intent: string;
  analysis_details: Record<string, unknown>;
  business: number;
  business_name: string;
  brand: number;
  brand_name: string;
  generated_response: string;
  response_language: string;
  sentiment: string;
  maximum_similarity: number;
  uniqueness_score: number;
  most_similar_response: string;
  similarity_level: string;
  uniqueness_flagged: boolean;
  guardrail_status: 'Passed' | 'Flagged' | 'Blocked';
  approval_status: 'Pending' | 'Approved' | 'Rejected';
  publishing_status: 'Pending' | 'Published' | 'Failed' | 'Not Configured';
  manual_publishing_status: 'Not Ready' | 'Ready for Manual Publishing' | 'Manually Published';
  manually_published_at: string | null;
  manually_published_by: string;
  requires_manual_review: boolean;
  manual_review_reason: string;
  generation_attempts: number;
  error_details: string;
  generated_at: string;
  approved_at: string | null;
  published_at: string | null;
  guardrail_flags: GuardrailFlag[];
  approval_logs: ApprovalLog[];
}

export interface ResponseHistoryItem {
  id: number;
  brand: number;
  brand_name: string;
  business: number;
  business_name: string;
  review: number;
  external_review_id: string;
  generated_response_record: number | null;
  generated_response: string;
  response_status: string;
  approval_status: 'Pending' | 'Approved' | 'Rejected';
  manual_publishing_status: 'Not Ready' | 'Ready for Manual Publishing' | 'Manually Published';
  created_at: string;
}

export interface UniquenessConfig {
  id: number;
  similarity_threshold: number;
  max_regeneration_attempts: number;
  comparison_scope: 'store' | 'brand';
  embedding_model: string;
  include_rejected_in_history: boolean;
  updated_at: string;
}

export interface ImportBatch {
  id: number;
  filename: string;
  status: string;
  total_rows: number;
  valid_rows: number;
  invalid_rows: number;
  duplicate_rows: number;
  error_report: Array<{ row: number; review_id: string; type: string; messages: string[] }>;
  created_at: string;
}

export interface BulkGenerationJob {
  id: number;
  status: string;
  total_reviews: number;
  processed_count: number;
  success_count: number;
  failed_count: number;
  error_details: Array<{ review_id: number; error: string }>;
  created_at: string;
}

export interface DashboardMetrics {
  total_reviews: number;
  total_responses: number;
  pending_approval: number;
  approved_responses: number;
  rejected_responses: number;
  published_responses: number;
  flagged_responses: number;
  sentiment_distribution: Array<{ name: string; value: number }>;
  recent_activity: Array<{
    id: number;
    external_review_id: string;
    business_name: string;
    brand_name: string;
    sentiment: string;
    uniqueness_score: number;
    guardrail_status: string;
    approval_status: string;
    publishing_status: string;
    created_at: string;
  }>;
  gbp_publishing_configured: boolean;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}
