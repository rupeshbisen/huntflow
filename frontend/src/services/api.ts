import { CandidateProfile, JobListing, DaemonStatus, LLMConfig, PlatformConnection, AnalyticsOverview, InterviewPrepData } from '../types';

const BASE_URL = '/api';

export const API = {
  // Master Profile & 1-Click Platform Sync
  async getProfile(): Promise<CandidateProfile | null> {
    const res = await fetch(`${BASE_URL}/v1/profile/`);
    if (!res.ok) return null;
    return res.json();
  },

  async updateProfile(profile: Partial<CandidateProfile>): Promise<{ success: boolean; profile: CandidateProfile }> {
    const res = await fetch(`${BASE_URL}/v1/profile/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(profile)
    });
    return res.json();
  },

  // Platform Connections Management
  async getPlatforms(): Promise<PlatformConnection[]> {
    const res = await fetch(`${BASE_URL}/v1/profile/platforms`);
    return res.json();
  },

  async connectPlatform(data: { platform_key: string; session_cookie?: string; username?: string; password?: string; api_key?: string }): Promise<{ success: boolean; message: string; platform: PlatformConnection }> {
    const res = await fetch(`${BASE_URL}/v1/profile/platforms/connect`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    return res.json();
  },

  async startInteractiveLogin(data: { platform_key: string; username?: string; password?: string }): Promise<{
    status: 'SUCCESS' | '2FA_REQUIRED' | 'INPUT_REQUIRED' | 'ERROR';
    message: string;
    screenshot?: string;
    requires_otp?: boolean;
    is_connected?: boolean;
    platform?: PlatformConnection;
  }> {
    const res = await fetch(`${BASE_URL}/v1/profile/platforms/interactive-login/start`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    return res.json();
  },

  async submitLoginOtp(data: { platform_key: string; otp_code: string }): Promise<{
    status: 'SUCCESS' | '2FA_REQUIRED' | 'ERROR';
    message: string;
    screenshot?: string;
    requires_otp?: boolean;
    is_connected?: boolean;
    platform?: PlatformConnection;
  }> {
    const res = await fetch(`${BASE_URL}/v1/profile/platforms/interactive-login/otp`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data)
    });
    return res.json();
  },

  async disconnectPlatform(platform_key: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${BASE_URL}/v1/profile/platforms/disconnect`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ platform_key })
    });
    return res.json();
  },

  async syncPlatforms(): Promise<{ success: boolean; message: string; synced_platforms: string[] }> {
    const res = await fetch(`${BASE_URL}/v1/profile/sync`, { method: 'POST' });
    return res.json();
  },

  // Real Analytics & Pipeline CRM
  async getAnalytics(): Promise<AnalyticsOverview> {
    const res = await fetch(`${BASE_URL}/v1/analytics/overview`);
    return res.json();
  },

  // Job Requisitions & Semantic Ranking
  async getJobs(params: { platform?: string; workplace_type?: string; min_score?: number } = {}): Promise<JobListing[]> {
    const query = new URLSearchParams();
    if (params.platform && params.platform !== 'All') query.append('platform', params.platform);
    if (params.workplace_type && params.workplace_type !== 'All') query.append('workplace_type', params.workplace_type);
    if (params.min_score !== undefined) query.append('min_score', params.min_score.toString());

    const res = await fetch(`${BASE_URL}/v1/jobs/?${query.toString()}`);
    return res.json();
  },

  async triggerScrape(keyword: string, platform?: string): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${BASE_URL}/v1/jobs/scrape`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ keyword, platform })
    });
    return res.json();
  },

  // Autonomous Apply & Freelance Proposal Engine
  async startAutoApply(jobIds: string[], reviewMode: boolean = false): Promise<{ success: boolean; message: string }> {
    const res = await fetch(`${BASE_URL}/v1/apply/run`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ job_ids: jobIds, review_mode: reviewMode })
    });
    return res.json();
  },

  // Interview Prep Dossier
  async getInterviewPrep(jobId: string): Promise<InterviewPrepData> {
    const res = await fetch(`${BASE_URL}/v1/interview/${jobId}`);
    return res.json();
  },

  // 24/7 Cloud Background Daemon
  async getDaemonStatus(): Promise<DaemonStatus> {
    const res = await fetch(`${BASE_URL}/v1/daemon/status`);
    return res.json();
  },

  async triggerDaemonCycle(): Promise<{ status: string; message: string; results?: Record<string, unknown> }> {
    const res = await fetch(`${BASE_URL}/v1/daemon/trigger`, { method: 'POST' });
    return res.json();
  },

  async toggleDaemon(enable: boolean): Promise<{ success: boolean; daemon_running: boolean }> {
    const res = await fetch(`${BASE_URL}/v1/daemon/toggle?enable=${enable}`, { method: 'POST' });
    return res.json();
  },

  // Universal LLM Provider Config
  async getLLMConfig(): Promise<LLMConfig> {
    const res = await fetch(`${BASE_URL}/llm/config`);
    return res.json();
  },

  async updateLLMConfig(config: Record<string, unknown>): Promise<{ status: string; message: string }> {
    const res = await fetch(`${BASE_URL}/llm/config`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config)
    });
    return res.json();
  }
};
