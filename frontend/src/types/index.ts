export interface BackdropMetadata {
  room_type?: string;
  dominant_colors?: string[];
  wall_color?: string;
  wall_texture?: string;
  lighting?: string;
  interior_style?: string;
  furniture?: string[];
  mood?: string;
  suggested_painting_styles?: string[];
  room_size?: string;
}

export interface BackdropResponse {
  id: string;
  original_filename: string;
  status: string;
  metadata: BackdropMetadata | null;
  created_at: string;
  updated_at: string;
}

export interface BackdropDetailResponse extends BackdropResponse {
  room_type?: string;
  dominant_colors?: string[];
  wall_color?: string;
  wall_texture?: string;
  lighting?: string;
  interior_style?: string;
  furniture?: string[];
  mood?: string;
  suggested_painting_styles?: string[];
  room_size?: string;
  raw_llm_response?: Record<string, unknown>;
}

export interface BackdropListResponse {
  items: BackdropResponse[];
  total: number;
  page: number;
  page_size: number;
}

export interface UploadResponse {
  batch_id: string;
  status: string;
  total_images_found: number;
  skipped: number;
  queued_for_processing: number;
  status_url: string;
  created_at: string;
}

export interface FailureDetail {
  original_filename: string;
  backdrop_id: string;
  stage: string;
  error: string;
  retryable: boolean;
}

export interface BatchStatusResponse {
  batch_id: string;
  status: string;
  total: number;
  completed: number;
  failed: number;
  pending: number;
  progress_pct: number;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number | null;
  failures: FailureDetail[];
}

export interface MatchResult {
  rank: number;
  backdrop_id: string;
  score: number;
  metadata: BackdropMetadata | null;
}

export interface MatchResponse {
  request_id: string;
  painting_source: string;
  matched_at: string;
  results: MatchResult[];
  total_backdrops_searched: number;
  processing_time_ms: number;
  tier: string;
  llm_reranked: boolean;
}
