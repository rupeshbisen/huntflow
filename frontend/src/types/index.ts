export interface CandidateSkill {
  name: string;
  category: string;
  years: number;
}

export interface CandidateExperience {
  company: string;
  role: string;
  dates: string;
  bullets: string[];
}

export interface CandidateEducation {
  school: string;
  degree: string;
  year: string;
}

export interface CandidateProfile {
  id?: string;
  full_name: string;
  email: string;
  phone: string;
  location: string;
  headline: string;
  summary: string;
  linkedin_url?: string;
  github_url?: string;
  portfolio_url?: string;
  skills: CandidateSkill[];
  experience: CandidateExperience[];
  education: CandidateEducation[];
  target_roles?: string[];
  preferred_locations?: string[];
  excluded_companies?: string[];
  min_salary: number;
  target_salary: number;
  salary_currency: string;
  workplace_preference: 'Remote' | 'Hybrid' | 'On-site';
  authorized_to_work: boolean;
  requires_sponsorship: boolean;
  notice_period: string;
  daemon_enabled?: boolean;
  auto_apply_review_mode?: boolean;
  min_match_score?: number;
  freshness_preference?: '24h' | '3d' | '7d' | '14d' | 'any';
}

export interface JobListing {
  id: string;
  title: string;
  company: string;
  location: string;
  workplace_type: string;
  platform: string;
  apply_url: string;
  tags: string[];
  salary_min?: number;
  salary_max?: number;
  match_score: number;
  match_reason?: string;
  status: 'DISCOVERED' | 'SAVED' | 'APPLIED' | 'ARCHIVED';
  job_type?: 'Full-time' | 'Contract' | 'Freelance' | 'Hourly';
  posted_at?: string | null;
  created_at?: string;
}

export interface DiscoveredJobSummary {
  id: string;
  title: string;
  company: string;
  platform: string;
  location: string;
  workplace_type: string;
  match_score: number;
  apply_url: string;
  status: string;
  posted_at?: string | null;
}

export interface ProcessedJobSummary {
  id: string;
  title: string;
  company: string;
  platform: string;
  match_score: number;
  status: string;
  message: string;
  apply_url: string;
}

export interface ApplicationRecordItem {
  id: string;
  job_id: string;
  title: string;
  company: string;
  platform: string;
  location: string;
  workplace_type: string;
  match_score: number;
  apply_url: string;
  status: string;
  confirmation_token?: string | null;
  custom_cover_letter?: string | null;
  screening_answers?: Record<string, unknown> | null;
  screenshot_url?: string | null;
  timeline?: Array<Record<string, unknown>> | null;
  applied_at?: string | null;
}

export interface StarStory {
  question?: string;
  situation?: string;
  task?: string;
  action?: string;
  result?: string;
}

export interface InterviewPrepData {
  id?: string;
  company: string;
  role_title: string;
  company_overview?: string;
  star_stories?: StarStory[];
  technical_questions?: string[];
  system_design_topics?: string[];
  questions_to_ask_interviewer?: string[];
}

export interface TelemetryLog {
  id?: string;
  timestamp: number | string;
  level: 'INFO' | 'BOT_ACTION' | 'FORM_FILL' | 'SCREENING_QA' | 'ATTACHMENT' | 'REVIEW' | 'SUCCESS' | 'WARN' | 'ERROR';
  message: string;
  details?: Record<string, unknown>;
}

export interface DaemonStatus {
  enabled: boolean;
  is_running: boolean;
  interval_hours: number;
  min_match_score: number;
  max_apply_per_cycle: number;
  webhook_configured: boolean;
  last_run_time?: string;
  next_run_time?: string;
  stats: {
    total_cycles: number;
    jobs_scraped: number;
    applications_submitted: number;
    last_error?: string;
  };
  user_daemon_enabled?: boolean;
  last_discovered_jobs?: DiscoveredJobSummary[];
  last_processed_jobs?: ProcessedJobSummary[];
}

export interface LLMConfig {
  provider: string;
  hasApiKey: boolean;
  model: string;
  details: {
    active_provider: string;
    gemini_configured: boolean;
    openai_configured: boolean;
    claude_configured: boolean;
    custom_llm_configured: boolean;
    custom_base_url?: string;
    active_model: string;
  };
}

export interface SubscriptionPlanInfo {
  id: string;
  plan_key: string;
  name: string;
  tier_level: number;
  max_connected_portals: number;
  max_daily_applications: number;
  daemon_interval_hours: number;
  auto_apply_enabled: boolean;
  portal_sync_enabled: boolean;
  monthly_price_cents?: number;
}

export interface FeatureFlagStatus {
  enabled: boolean;
  source: string;
  min_tier_level: number;
  description?: string;
}

export interface AuthUser {
  id: string;
  email: string;
  role: 'user' | 'admin';
  email_verified?: boolean;
  plan?: SubscriptionPlanInfo;
  flags?: Record<string, FeatureFlagStatus>;
  extension_token?: string | null;
  is_active: boolean;
}

export interface PlatformConnection {
  id?: string;
  portal_id?: string;
  platform_key: string;
  name: string;
  is_connected: boolean;
  auth_type: string;
  domains?: string[];
  login_url?: string | null;
  min_tier_level?: number;
  feature_flag_key?: string | null;
  is_enabled?: boolean;
  has_access?: boolean;
  locked_reason?: string | null;
  can_scrape?: boolean;
  can_auto_apply?: boolean;
  can_sync_profile?: boolean;
  supports_scraping?: boolean;
  supports_auto_apply?: boolean;
  supports_profile_sync?: boolean;
  profile_sync_status: string;
  last_synced_at?: string | null;
  last_profile_synced_at?: string | null;
  last_error?: string | null;
  matched_jobs_count?: number;
}

export interface PortalSyncLogItem {
  id: string;
  platform_key: string;
  portal_name: string;
  status: string;
  fields_synced: string[];
  fields_skipped: string[];
  message?: string | null;
  created_at?: string | null;
}

export interface AdminPortalItem {
  id: string;
  platform_key: string;
  name: string;
  auth_type: string;
  domains: string[];
  auth_cookie_names: string[];
  login_url?: string | null;
  min_tier_level: number;
  feature_flag_key?: string | null;
  supports_scraping: boolean;
  supports_auto_apply: boolean;
  supports_profile_sync: boolean;
  is_enabled: boolean;
  sort_order: number;
}

export interface AdminFeatureFlagItem {
  id: string;
  flag_key: string;
  description?: string | null;
  default_enabled: boolean;
  min_tier_level: number;
  rollout_percentage: number;
}

export interface AdminPlanAccessItem {
  id: string;
  plan_id: string;
  portal_id: string;
  can_scrape: boolean;
  can_auto_apply: boolean;
  can_sync_profile: boolean;
}

export interface AdminUserItem {
  id: string;
  email: string;
  role: string;
  plan_id: string;
  plan_key: string;
  is_active: boolean;
  full_name?: string | null;
  headline?: string | null;
  overrides: Array<{ flag_key: string; is_enabled: boolean; reason?: string | null }>;
  created_at?: string | null;
}

export interface AdminOverviewData {
  plans: SubscriptionPlanInfo[];
  portals: AdminPortalItem[];
  feature_flags: AdminFeatureFlagItem[];
  plan_portal_access: AdminPlanAccessItem[];
  users: AdminUserItem[];
}

export interface AnalyticsOverview {
  metrics: {
    total_jobs: number;
    total_applications: number;
    interviews_count: number;
    interview_rate: string;
    avg_match_score: string;
    active_platforms: number;
  };
  pipeline_stages: {
    stage: string;
    count: number;
    color: string;
  }[];
  platform_performance: {
    platform: string;
    applied: number;
    interviews: number;
    success_rate: string;
  }[];
}
