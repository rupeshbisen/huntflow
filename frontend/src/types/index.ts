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
  min_salary: number;
  target_salary: number;
  salary_currency: string;
  workplace_preference: 'Remote' | 'Hybrid' | 'On-site';
  authorized_to_work: boolean;
  requires_sponsorship: boolean;
  notice_period: string;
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

export interface PlatformConnection {
  id?: string;
  platform_key: string;
  name: string;
  is_connected: boolean;
  auth_type: string;
  profile_sync_status: string;
  last_synced_at?: string;
  last_error?: string;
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
