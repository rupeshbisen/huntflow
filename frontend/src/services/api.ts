import {
  CandidateProfile,
  JobListing,
  DaemonStatus,
  LLMConfig,
  PlatformConnection,
  AnalyticsOverview,
  InterviewPrepData,
  DiscoveredJobSummary,
  ProcessedJobSummary,
  ApplicationRecordItem,
} from '../types';

const BASE_URL = '/api';

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
}

/**
 * Centralized, typed HTTP client wrapper.
 * Automatically handles JSON headers, body stringification, base URL, and error checking.
 */
async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { body, headers, ...rest } = options;
  const config: RequestInit = {
    ...rest,
    headers: {
      ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...headers,
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  };

  const res = await fetch(`${BASE_URL}${endpoint}`, config);

  if (!res.ok) {
    let errorDetail = `Request failed with status ${res.status}`;
    try {
      const errJson = await res.json();
      errorDetail = errJson.detail || errJson.message || errorDetail;
    } catch {
      // Ignore JSON parse errors on non-200 responses
    }
    throw new Error(errorDetail);
  }

  return res.json();
}

// Request helpers
const get = <T>(endpoint: string, options?: RequestOptions) => request<T>(endpoint, { method: 'GET', ...options });
const post = <T>(endpoint: string, body?: unknown, options?: RequestOptions) => request<T>(endpoint, { method: 'POST', body, ...options });

export const API = {
  // Master Profile & 1-Click Platform Sync
  async getProfile(): Promise<CandidateProfile | null> {
    try {
      return await get<CandidateProfile>('/v1/profile');
    } catch {
      return null;
    }
  },

  updateProfile: (profile: Partial<CandidateProfile>) =>
    post<{ success: boolean; profile: CandidateProfile }>('/v1/profile', profile),

  // Platform Connections Management
  getPlatforms: () =>
    get<PlatformConnection[]>('/v1/profile/platforms'),

  connectPlatform: (data: { platform_key: string; session_cookie?: string; username?: string; password?: string; api_key?: string }) =>
    post<{ success: boolean; message: string; platform: PlatformConnection }>('/v1/profile/platforms/connect', data),

  disconnectPlatform: (platform_key: string) =>
    post<{ success: boolean; message: string }>('/v1/profile/platforms/disconnect', { platform_key }),

  syncPlatforms: () =>
    post<{ success: boolean; message: string; synced_platforms: string[] }>('/v1/profile/sync'),

  // Real Analytics & Pipeline CRM
  getAnalytics: () =>
    get<AnalyticsOverview>('/v1/analytics/overview'),

  // Job Requisitions & Semantic Ranking
  getJobs: (params: { platform?: string; workplace_type?: string; min_score?: number } = {}) => {
    const query = new URLSearchParams();
    if (params.platform && params.platform !== 'All') query.append('platform', params.platform);
    if (params.workplace_type && params.workplace_type !== 'All') query.append('workplace_type', params.workplace_type);
    if (params.min_score !== undefined) query.append('min_score', params.min_score.toString());
    const qs = query.toString();
    return get<JobListing[]>(`/v1/jobs${qs ? `?${qs}` : ''}`);
  },

  triggerScrape: (keyword: string, platform?: string) =>
    post<{
      success: boolean;
      message: string;
      jobs_ingested?: number;
      details?: {
        fetched_total?: number;
        new_jobs_ingested?: number;
        platforms?: Record<string, number>;
        keyword_used?: string;
        ingested_jobs?: DiscoveredJobSummary[];
      };
    }>('/v1/jobs/scrape', { keyword, platform }),

  // Autonomous Apply & Freelance Proposal Engine
  startAutoApply: (jobIds: string[], reviewMode: boolean = false) =>
    post<{ success: boolean; message: string }>('/v1/apply/run', { job_ids: jobIds, review_mode: reviewMode }),

  getApplications: () =>
    get<ApplicationRecordItem[]>('/v1/apply/records'),

  // Interview Prep Dossier
  getInterviewPrep: (jobId: string) =>
    get<InterviewPrepData>(`/v1/interview/${jobId}`),

  // 24/7 Cloud Background Daemon
  getDaemonStatus: () =>
    get<DaemonStatus>('/v1/daemon/status'),

  triggerDaemonCycle: () =>
    post<{
      success?: boolean;
      status?: string;
      message: string;
      result?: {
        status?: string;
        applied_count?: number;
        applied_jobs?: string[];
        processed_jobs?: ProcessedJobSummary[];
        ingest_stats?: {
          fetched_total?: number;
          new_jobs_ingested?: number;
          platforms?: Record<string, number>;
          keyword_used?: string;
          ingested_jobs?: DiscoveredJobSummary[];
        };
      };
    }>('/v1/daemon/trigger'),

  toggleDaemon: (enable: boolean) =>
    post<{ success: boolean; daemon_running: boolean }>(`/v1/daemon/toggle?enable=${enable}`),

  // Universal LLM Provider Config
  getLLMConfig: () =>
    get<LLMConfig>('/llm/config'),

  updateLLMConfig: (config: Record<string, unknown>) =>
    post<{ status: string; message: string }>('/llm/config', config),
};
