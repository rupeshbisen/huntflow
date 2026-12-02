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
  AuthUser,
  PortalSyncLogItem,
  AdminOverviewData,
} from '../types';

const BASE_URL = '/api';
const TOKEN_STORAGE_KEY = 'huntflow_jwt';

export function getAuthToken(): string | null {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setAuthToken(token: string | null): void {
  if (typeof window === 'undefined') return;
  if (token) {
    window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

interface RequestOptions extends Omit<RequestInit, 'body'> {
  body?: unknown;
}

export class ApiError extends Error {
  status: number;
  requiresVerification?: boolean;
  email?: string;
  otpChannel?: string;
  cooldownSeconds?: number;
  retryAfter?: number;
  errorCode?: string;

  constructor(
    message: string,
    status: number,
    extra?: {
      requiresVerification?: boolean;
      email?: string;
      otpChannel?: string;
      cooldownSeconds?: number;
      retryAfter?: number;
      errorCode?: string;
    },
  ) {
    super(message);
    this.status = status;
    this.requiresVerification = extra?.requiresVerification;
    this.email = extra?.email;
    this.otpChannel = extra?.otpChannel;
    this.cooldownSeconds = extra?.cooldownSeconds;
    this.retryAfter = extra?.retryAfter;
    this.errorCode = extra?.errorCode;
  }
}

function parseRetryAfter(detail: string, jsonValue?: unknown, headerValue?: string | null): number | undefined {
  if (typeof jsonValue === 'number' && Number.isFinite(jsonValue) && jsonValue > 0) {
    return Math.ceil(jsonValue);
  }
  if (headerValue) {
    const parsed = Number.parseInt(headerValue, 10);
    if (Number.isFinite(parsed) && parsed > 0) {
      return parsed;
    }
  }
  const minSecMatch = detail.match(/(\d+)m\s+(\d+)s/i);
  if (minSecMatch) {
    return Number.parseInt(minSecMatch[1], 10) * 60 + Number.parseInt(minSecMatch[2], 10);
  }
  const minOnlyMatch = detail.match(/\bin\s+(\d+)m\b/i);
  if (minOnlyMatch) {
    return Number.parseInt(minOnlyMatch[1], 10) * 60;
  }
  const secOnlyMatch = detail.match(/(\d+)s/i);
  if (secOnlyMatch) {
    return Number.parseInt(secOnlyMatch[1], 10);
  }
  return undefined;
}

async function request<T>(endpoint: string, options: RequestOptions = {}): Promise<T> {
  const { body, headers, ...rest } = options;
  const token = getAuthToken();
  const config: RequestInit = {
    ...rest,
    headers: {
      ...(body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
    },
    ...(body ? { body: JSON.stringify(body) } : {}),
  };

  const res = await fetch(`${BASE_URL}${endpoint}`, config);

  if (!res.ok) {
    let errorDetail = `Request failed with status ${res.status}`;
    let extra:
      | {
          requiresVerification?: boolean;
          email?: string;
          otpChannel?: string;
          cooldownSeconds?: number;
          retryAfter?: number;
          errorCode?: string;
        }
      | undefined;
    const retryAfterHeader = res.headers.get('Retry-After');
    try {
      const errJson = await res.json();
      errorDetail = errJson.detail || errJson.message || errorDetail;
      extra = {
        requiresVerification: Boolean(errJson.requires_verification),
        email: errJson.email,
        otpChannel: errJson.otp_channel,
        cooldownSeconds: typeof errJson.cooldown_seconds === 'number' ? errJson.cooldown_seconds : undefined,
        retryAfter:
          res.status === 429
            ? parseRetryAfter(errorDetail, errJson.retry_after, retryAfterHeader)
            : undefined,
        errorCode: errJson.error_code,
      };
    } catch {
      if (res.status === 429) {
        extra = {
          retryAfter: parseRetryAfter(errorDetail, undefined, retryAfterHeader),
        };
      }
    }
    if (res.status === 401 && !endpoint.startsWith('/v1/auth/')) {
      setAuthToken(null);
    }
    throw new ApiError(errorDetail, res.status, extra);
  }

  return res.json();
}

const get = <T>(endpoint: string, options?: RequestOptions) =>
  request<T>(endpoint, { method: 'GET', ...options });
const post = <T>(endpoint: string, body?: unknown, options?: RequestOptions) =>
  request<T>(endpoint, { method: 'POST', body, ...options });
const patch = <T>(endpoint: string, body?: unknown, options?: RequestOptions) =>
  request<T>(endpoint, { method: 'PATCH', body, ...options });

export const API = {
  // SaaS Authentication, Resend OTP & Account
  getAuthConfig: () =>
    get<{ resend_configured: boolean; turnstile_site_key?: string | null; otp_expire_minutes: number }>(
      '/v1/auth/config',
    ),

  register: (payload: { email: string; password: string; full_name?: string; turnstile_token?: string }) =>
    post<{
      requires_verification: boolean;
      email: string;
      otp_channel: string;
      cooldown_seconds?: number;
      message: string;
    }>(
      '/v1/auth/register',
      payload,
    ),

  verifyOtp: async (payload: { email: string; otp: string }) => {
    const res = await post<{ access_token: string; token_type: string; user: AuthUser }>(
      '/v1/auth/verify-otp',
      payload,
    );
    setAuthToken(res.access_token);
    return res;
  },

  resendOtp: (payload: { email: string; turnstile_token?: string }) =>
    post<{
      success: boolean;
      already_verified?: boolean;
      otp_channel?: string;
      cooldown_seconds?: number;
      message: string;
    }>(
      '/v1/auth/resend-otp',
      payload,
    ),

  login: async (payload: { email: string; password: string }) => {
    const res = await post<{ access_token: string; token_type: string; user: AuthUser }>(
      '/v1/auth/login',
      payload,
    );
    setAuthToken(res.access_token);
    return res;
  },

  forgotPassword: (payload: { email: string; turnstile_token?: string }) =>
    post<{
      success: boolean;
      email: string;
      otp_channel: string;
      cooldown_seconds?: number;
      message: string;
    }>('/v1/auth/forgot-password', payload),

  resetPassword: async (payload: { email: string; otp: string; new_password: string }) => {
    const res = await post<{ access_token: string; token_type: string; user: AuthUser }>(
      '/v1/auth/reset-password',
      payload,
    );
    setAuthToken(res.access_token);
    return res;
  },

  logout: () => {
    setAuthToken(null);
  },

  getMe: () =>
    get<{ user: AuthUser; portals: PlatformConnection[] }>('/v1/auth/me'),

  rotateExtensionToken: () =>
    post<{ success: boolean; extension_token: string }>('/v1/auth/extension-token/rotate'),

  // Master Profile & Dynamic Platform Sync
  async getProfile(): Promise<CandidateProfile | null> {
    try {
      return await get<CandidateProfile>('/v1/profile');
    } catch {
      return null;
    }
  },

  updateProfile: (profile: Partial<CandidateProfile>) =>
    post<{
      success: boolean;
      profile: CandidateProfile;
      scrape_triggered?: boolean;
      jobs_ingested?: number;
      ingested_jobs?: DiscoveredJobSummary[];
    }>('/v1/profile', profile),

  parseResume: async (file: File) => {
    const form = new FormData();
    form.append('file', file);
    const token = getAuthToken();
    const res = await fetch(`${BASE_URL}/v1/profile/parse-resume`, {
      method: 'POST',
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      body: form,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      throw new ApiError(data.detail || `Resume parse failed (HTTP ${res.status})`, res.status);
    }
    return data as {
      success: boolean;
      filename: string;
      chars_extracted: number;
      resume_master_path: string;
      parsed: Partial<CandidateProfile>;
    };
  },

  getPlatforms: () =>
    get<PlatformConnection[]>('/v1/profile/platforms'),

  connectPlatform: (data: {
    platform_key: string;
    session_cookie?: string;
    username?: string;
    password?: string;
    api_key?: string;
  }) =>
    post<{
      success: boolean;
      message: string;
      platform: PlatformConnection;
      jobs_matched_count?: number;
      new_jobs_matched?: number;
      matched_jobs?: DiscoveredJobSummary[];
      discovery_status?: string;
      discovery_message?: string;
    }>('/v1/profile/platforms/connect', data),

  disconnectPlatform: (platform_key: string) =>
    post<{ success: boolean; message: string }>('/v1/profile/platforms/disconnect', { platform_key }),

  syncPlatforms: () =>
    post<{ success: boolean; message: string; synced_platforms: string[] }>('/v1/profile/sync', {}),

  syncPortalsToMaster: (portalKeys?: string[]) =>
    post<{
      success: boolean;
      message: string;
      results: Array<{
        platform_key: string;
        name: string;
        status: string;
        fields_synced: string[];
        fields_skipped: string[];
        message: string;
      }>;
    }>('/v1/profile/sync-portals', portalKeys ? { portal_keys: portalKeys } : {}),

  getSyncLogs: () =>
    get<PortalSyncLogItem[]>('/v1/profile/sync-logs'),

  // Analytics & Pipeline CRM
  getAnalytics: () =>
    get<AnalyticsOverview>('/v1/analytics/overview'),

  // Job Requisitions & Semantic Ranking
  getJobs: (params: { platform?: string; workplace_type?: string; min_score?: number; freshness?: string } = {}) => {
    const query = new URLSearchParams();
    if (params.platform && params.platform !== 'All') query.append('platform', params.platform);
    if (params.workplace_type && params.workplace_type !== 'All') query.append('workplace_type', params.workplace_type);
    if (params.min_score !== undefined) query.append('min_score', params.min_score.toString());
    if (params.freshness && params.freshness !== 'any' && params.freshness !== 'all') {
      query.append('freshness', params.freshness);
    }
    const qs = query.toString();
    return get<JobListing[]>(`/v1/jobs${qs ? `?${qs}` : ''}`);
  },

  triggerScrape: (keyword: string, platform?: string, freshness?: string) =>
    post<{
      success: boolean;
      message: string;
      jobs_ingested?: number;
      details?: {
        fetched_total?: number;
        new_jobs_ingested?: number;
        platforms?: string[];
        keyword_used?: string;
        freshness_used?: string;
        ingested_jobs?: DiscoveredJobSummary[];
      };
    }>('/v1/jobs/scrape', { keyword, platform, freshness }),

  // Autonomous Apply Engine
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
        applied_jobs?: Array<Record<string, unknown>>;
        processed_jobs?: ProcessedJobSummary[];
        ingest_stats?: {
          fetched_total?: number;
          new_jobs_ingested?: number;
          platforms?: string[];
          keyword_used?: string;
          ingested_jobs?: DiscoveredJobSummary[];
        };
      };
    }>('/v1/daemon/trigger'),

  toggleDaemon: (enable: boolean) =>
    post<{ success: boolean; daemon_running: boolean; user_daemon_enabled?: boolean }>(`/v1/daemon/toggle?enable=${enable}`),

  // Universal LLM Provider Config
  getLLMConfig: () =>
    get<LLMConfig>('/llm/config'),

  updateLLMConfig: (config: Record<string, unknown>) =>
    post<{ status: string; message: string }>('/llm/config', config),

  // SaaS Admin: Plans, Dynamic Portals & Feature Flags
  getAdminOverview: () =>
    get<AdminOverviewData>('/v1/admin/overview'),

  upsertPortal: (payload: Record<string, unknown>) =>
    post<{ success: boolean }>('/v1/admin/portals', payload),

  updatePortal: (portalId: string, payload: Record<string, unknown>) =>
    patch<{ success: boolean }>(`/v1/admin/portals/${portalId}`, payload),

  updatePlanPortalAccess: (
    planId: string,
    payload: { portal_id: string; can_scrape?: boolean; can_auto_apply?: boolean; can_sync_profile?: boolean },
  ) => post<{ success: boolean }>(`/v1/admin/plans/${planId}/portals`, payload),

  upsertFeatureFlag: (payload: { flag_key: string; description?: string; default_enabled?: boolean; min_tier_level?: number }) =>
    post<{ success: boolean }>('/v1/admin/feature-flags', payload),

  updateUserPlan: (userId: string, payload: { plan_id?: string; plan_key?: string; role?: string; is_active?: boolean }) =>
    post<{ success: boolean }>(`/v1/admin/users/${userId}/plan`, payload),

  setUserOverride: (userId: string, payload: { flag_key: string; is_enabled?: boolean; reason?: string; remove?: boolean }) =>
    post<{ success: boolean }>(`/v1/admin/users/${userId}/overrides`, payload),
};
