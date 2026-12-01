"use client";

import React, { useState, useEffect, useCallback } from "react";
import { Navbar, AppTab } from "../components/Navbar";
import { JobFeed } from "../components/JobFeed";
import { TelemetryStage } from "../components/TelemetryStage";
import { ProfileView } from "../components/ProfileView";
import { AuthView } from "../components/AuthView";
import { AdminPanel } from "../components/AdminPanel";
import { DaemonSettingsModal } from "../components/DaemonSettingsModal";
import { InterviewModal } from "../components/InterviewModal";
import { PlatformModal } from "../components/PlatformModal";
import { API, getAuthToken } from "../services/api";
import {
  AuthUser,
  CandidateProfile,
  JobListing,
  DaemonStatus,
  LLMConfig,
  PlatformConnection,
  PortalSyncLogItem,
  AnalyticsOverview,
  InterviewPrepData,
  ApplicationRecordItem,
  DiscoveredJobSummary,
} from "../types";
import {
  BarChart3,
  Rocket,
  Building,
  ArrowUpRight,
  ExternalLink,
  CheckCircle2,
  Sparkles,
} from "lucide-react";

export default function Home() {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [activeTab, setActiveTab] = useState<AppTab>("jobs");
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [jobs, setJobs] = useState<JobListing[]>([]);
  const [applications, setApplications] = useState<ApplicationRecordItem[]>([]);
  const [recentDiscovered, setRecentDiscovered] = useState<
    DiscoveredJobSummary[]
  >([]);
  const [platforms, setPlatforms] = useState<PlatformConnection[]>([]);
  const [syncLogs, setSyncLogs] = useState<PortalSyncLogItem[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [daemonStatus, setDaemonStatus] = useState<DaemonStatus | null>(null);
  const [llmConfig, setLLMConfig] = useState<LLMConfig | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [syncingPortals, setSyncingPortals] = useState<boolean>(false);
  const [scraping, setScraping] = useState<boolean>(false);
  const [hunting, setHunting] = useState<boolean>(false);
  const [showDaemonModal, setShowDaemonModal] = useState<boolean>(false);
  const [showPlatformModal, setShowPlatformModal] = useState<boolean>(false);
  const [interviewJob, setInterviewJob] = useState<JobListing | null>(null);
  const [interviewPrepData, setInterviewPrepData] =
    useState<InterviewPrepData | null>(null);

  const loadWorkspaceData = useCallback(async () => {
    const [
      meData,
      profData,
      jobsData,
      appsData,
      dStatus,
      lConfig,
      platData,
      analyticsData,
      logsData,
    ] = await Promise.all([
      API.getMe().catch(() => null),
      API.getProfile().catch(() => null),
      API.getJobs().catch(() => []),
      API.getApplications().catch(() => []),
      API.getDaemonStatus().catch(() => null),
      API.getLLMConfig().catch(() => null),
      API.getPlatforms().catch(() => []),
      API.getAnalytics().catch(() => null),
      API.getSyncLogs().catch(() => []),
    ]);

    if (meData?.user) setUser(meData.user);
    setProfile(profData);
    setJobs(jobsData || []);
    setApplications(appsData || []);
    setDaemonStatus(dStatus);
    if (dStatus?.last_discovered_jobs?.length) {
      setRecentDiscovered(dStatus.last_discovered_jobs);
    }
    setLLMConfig(lConfig);
    setPlatforms(platData || []);
    setAnalytics(analyticsData);
    setSyncLogs(logsData || []);
  }, []);

  useEffect(() => {
    let ignore = false;

    async function boot() {
      const token = getAuthToken();
      if (!token) {
        await Promise.resolve();
        if (!ignore) setLoading(false);
        return;
      }
      try {
        const me = await API.getMe();
        if (ignore) return;
        setUser(me.user);
        await loadWorkspaceData();
      } catch {
        API.logout();
        if (!ignore) setUser(null);
      } finally {
        if (!ignore) setLoading(false);
      }
    }

    void boot();
    return () => {
      ignore = true;
    };
  }, [loadWorkspaceData]);

  const handleAuthenticated = async (authUser: AuthUser) => {
    setUser(authUser);
    setLoading(true);
    try {
      await loadWorkspaceData();
    } finally {
      setLoading(false);
    }
  };

  const handleLogout = () => {
    API.logout();
    setUser(null);
    setProfile(null);
    setJobs([]);
    setApplications([]);
    setPlatforms([]);
    setSyncLogs([]);
    setAnalytics(null);
    setActiveTab("jobs");
  };

  const handleRotateExtensionToken = async () => {
    const res = await API.rotateExtensionToken();
    setUser((prev) =>
      prev ? { ...prev, extension_token: res.extension_token } : prev,
    );
  };

  const handleSyncPlatforms = async () => {
    setSyncing(true);
    try {
      const res = await API.syncPlatforms();
      const updatedPlatforms = await API.getPlatforms();
      setPlatforms(updatedPlatforms);
      alert(res.message);
    } catch {
      alert("Error verifying portal sessions.");
    } finally {
      setSyncing(false);
    }
  };

  const handleSyncPortalsToMaster = async () => {
    setSyncingPortals(true);
    try {
      const res = await API.syncPortalsToMaster();
      const [updatedPlatforms, logsData] = await Promise.all([
        API.getPlatforms().catch(() => []),
        API.getSyncLogs().catch(() => []),
      ]);
      if (updatedPlatforms.length > 0) setPlatforms(updatedPlatforms);
      setSyncLogs(logsData);
      alert(res.message);
    } catch (err) {
      alert(
        err instanceof Error
          ? err.message
          : "Error pushing Master Profile to portals.",
      );
    } finally {
      setSyncingPortals(false);
    }
  };

  const handleConnectPlatform = async (data: {
    platform_key: string;
    session_cookie?: string;
    username?: string;
    password?: string;
    api_key?: string;
  }) => {
    try {
      const res = await API.connectPlatform(data);
      const [updated, refreshedJobs] = await Promise.all([
        API.getPlatforms().catch(() => []),
        API.getJobs().catch(() => []),
      ]);
      if (updated.length > 0) setPlatforms(updated);
      if (refreshedJobs.length > 0) setJobs(refreshedJobs);
      if (res.matched_jobs?.length) {
        setRecentDiscovered(res.matched_jobs);
      }
      return res;
    } catch (err) {
      alert(err instanceof Error ? err.message : "Failed to connect portal.");
    }
  };

  const handleDisconnectPlatform = async (platform_key: string) => {
    try {
      await API.disconnectPlatform(platform_key);
      const updated = await API.getPlatforms();
      setPlatforms(updated);
    } catch (err) {
      console.error("Failed to disconnect platform:", err);
    }
  };

  const handleSaveProfile = async (updated: CandidateProfile) => {
    try {
      const res = await API.updateProfile(updated);
      if (res.profile) setProfile(res.profile);
      if (res.ingested_jobs?.length) {
        setRecentDiscovered(res.ingested_jobs);
      }
      const [refreshedJobs, refreshedAnalytics] = await Promise.all([
        API.getJobs(),
        API.getAnalytics(),
      ]);
      setJobs(refreshedJobs);
      setAnalytics(refreshedAnalytics);
    } catch (err) {
      console.error("Failed to update profile:", err);
    }
  };

  const handleTabChange = (tab: AppTab) => {
    setActiveTab(tab);
    if (tab === "analytics" || tab === "telemetry" || tab === "applications") {
      Promise.all([
        API.getApplications().catch(() => null),
        API.getDaemonStatus().catch(() => null),
        API.getAnalytics().catch(() => null),
        API.getJobs().catch(() => null),
      ]).then(([appsData, dStatus, analyticsData, jobsData]) => {
        if (appsData) setApplications(appsData);
        if (dStatus) setDaemonStatus(dStatus);
        if (analyticsData) setAnalytics(analyticsData);
        if (jobsData) setJobs(jobsData);
      });
    }
  };

  const handleScrapeJobs = async (keyword: string, platform?: string, freshness?: string) => {
    setScraping(true);
    try {
      const res = await API.triggerScrape(keyword, platform, freshness);
      if (res.details?.ingested_jobs?.length) {
        setRecentDiscovered(res.details.ingested_jobs);
      }
      const [refreshedJobs, refreshedAnalytics] = await Promise.all([
        API.getJobs(),
        API.getAnalytics(),
      ]);
      setJobs(refreshedJobs);
      setAnalytics(refreshedAnalytics);
    } catch (err) {
      console.error("Error scraping positions:", err);
    } finally {
      setScraping(false);
    }
  };

  const handleAutoApplyBatch = async (jobIds: string[], reviewMode: boolean = false) => {
    if (!jobIds.length) return;
    handleTabChange("telemetry");
    try {
      await API.startAutoApply(jobIds, reviewMode);
      const [refreshedApps, refreshedJobs, refreshedAnalytics] =
        await Promise.all([
          API.getApplications().catch(() => []),
          API.getJobs().catch(() => []),
          API.getAnalytics().catch(() => null),
        ]);
      setApplications(refreshedApps);
      if (refreshedJobs.length > 0) setJobs(refreshedJobs);
      if (refreshedAnalytics) setAnalytics(refreshedAnalytics);
    } catch (err) {
      console.error("Failed to start batch auto-apply:", err);
    }
  };

  const handleAutoApply = async (job: JobListing, reviewMode: boolean) => {
    handleTabChange("telemetry");
    try {
      await API.startAutoApply([job.id], reviewMode);
      const [refreshedApps, refreshedJobs, refreshedAnalytics] =
        await Promise.all([
          API.getApplications().catch(() => []),
          API.getJobs().catch(() => []),
          API.getAnalytics().catch(() => null),
        ]);
      setApplications(refreshedApps);
      if (refreshedJobs.length > 0) setJobs(refreshedJobs);
      if (refreshedAnalytics) setAnalytics(refreshedAnalytics);
    } catch (err) {
      console.error("Failed to start auto-apply:", err);
    }
  };

  const handleTriggerAutomationHunt = async () => {
    setHunting(true);
    handleTabChange("telemetry");
    try {
      const res = await API.triggerDaemonCycle();
      if (res.result?.ingest_stats?.ingested_jobs?.length) {
        setRecentDiscovered(res.result.ingest_stats.ingested_jobs);
      }
      const [
        refreshedJobs,
        refreshedApps,
        refreshedAnalytics,
        refreshedDaemon,
      ] = await Promise.all([
        API.getJobs(),
        API.getApplications().catch(() => []),
        API.getAnalytics(),
        API.getDaemonStatus(),
      ]);
      setJobs(refreshedJobs);
      setApplications(refreshedApps);
      setAnalytics(refreshedAnalytics);
      setDaemonStatus(refreshedDaemon);
    } catch (err) {
      console.error("Failed to trigger hunting cycle:", err);
    } finally {
      setHunting(false);
    }
  };

  const handleOpenInterviewPrep = async (job: JobListing) => {
    setInterviewJob(job);
    try {
      const prep = await API.getInterviewPrep(job.id);
      setInterviewPrepData(prep);
    } catch (e) {
      console.error("Error fetching interview prep:", e);
    }
  };

  const handleToggleDaemon = async (enable: boolean) => {
    try {
      await API.toggleDaemon(enable);
      const refreshedStatus = await API.getDaemonStatus();
      setDaemonStatus(refreshedStatus);
    } catch (err) {
      console.error("Error toggling daemon:", err);
    }
  };

  const connectedPlatformsCount = platforms.filter(
    (p) => p.is_connected,
  ).length;

  if (!loading && !user) {
    return <AuthView onAuthenticated={handleAuthenticated} />;
  }

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col font-sans selection:bg-primary-container selection:text-neutral-dark">
      <Navbar
        activeTab={activeTab}
        setActiveTab={handleTabChange}
        daemonStatus={daemonStatus}
        llmConfig={llmConfig}
        user={user}
        onLogout={handleLogout}
        onOpenDaemonSettings={() => setShowDaemonModal(true)}
        onOpenPlatformModal={() => setShowPlatformModal(true)}
        connectedCount={connectedPlatformsCount}
        totalPortalsCount={platforms.length || 12}
        applicationsCount={applications.length}
        onTriggerHunt={handleTriggerAutomationHunt}
        isHunting={hunting}
      />

      {/* Main Container */}
      <main className="flex-1 max-w-340 w-full mx-auto px-4 sm:px-6 lg:px-10 py-6">
        {loading ? (
          <div className="flex flex-col items-center justify-center h-72 text-on-surface-variant space-y-4">
            <div className="w-10 h-10 border-2 border-primary-container border-t-transparent rounded-full animate-spin" />
            <span className="font-label-sm text-outline tracking-widest">
              Connecting to HuntFlow SaaS Core &amp; Vector Storage...
            </span>
          </div>
        ) : (
          <>
            {/* Tab 1: Job Feed & Real-time Discovery */}
            {activeTab === "jobs" && (
              <JobFeed
                jobs={jobs}
                platforms={platforms}
                onAutoApply={handleAutoApply}
                onAutoApplyBatch={(ids) => handleAutoApplyBatch(ids, false)}
                onOpenInterviewPrep={handleOpenInterviewPrep}
                onScrapeJobs={handleScrapeJobs}
                scraping={scraping}
                defaultFreshness={profile?.freshness_preference || "3d"}
                defaultKeyword={profile?.target_roles?.[0] || profile?.headline || ""}
                onTriggerHunt={handleTriggerAutomationHunt}
                recentDiscovered={recentDiscovered}
                onDismissRecent={() => setRecentDiscovered([])}
              />
            )}

            {/* Tab 1B: Dedicated Applications Tracker */}
            {activeTab === "applications" && (
              <div className="space-y-6">
                <div className="card-luxury p-6 lg:p-8 flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h2 className="font-headline-md text-on-surface flex items-center gap-2.5">
                      <CheckCircle2 className="w-6 h-6 text-secondary" />
                      <span>Applied Jobs &amp; Autonomous Submissions</span>
                    </h2>
                    <p className="font-body-sm text-on-surface-variant mt-1">
                      Track every Easy Apply &amp; ATS submission, tailored cover letter, and screening response handled by your agent.
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <button
                      type="button"
                      onClick={() => handleTabChange("jobs")}
                      className="btn-secondary text-xs"
                    >
                      Browse Job Feed
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        handleAutoApplyBatch(
                          jobs.filter((j) => j.status !== "APPLIED").slice(0, 5).map((j) => j.id),
                          false,
                        )
                      }
                      disabled={jobs.filter((j) => j.status !== "APPLIED").length === 0}
                      className="btn-primary text-xs disabled:opacity-50"
                    >
                      <Rocket className="w-3.5 h-3.5" />
                      <span>Start Auto-Apply (Top 5)</span>
                    </button>
                  </div>
                </div>

                {/* Status Summary */}
                <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                  <div className="card-luxury px-4 py-3.5">
                    <p className="text-[11px] font-medium text-outline">Total Records</p>
                    <p className="text-xl font-bold font-mono text-on-surface mt-0.5">
                      {applications.length}
                    </p>
                  </div>
                  <div className="card-luxury px-4 py-3.5">
                    <p className="text-[11px] font-medium text-outline">Submitted (Applied)</p>
                    <p className="text-xl font-bold font-mono text-secondary mt-0.5">
                      {applications.filter((a) => a.status === "APPLIED").length}
                    </p>
                  </div>
                  <div className="card-luxury px-4 py-3.5">
                    <p className="text-[11px] font-medium text-outline">Tailored / Review</p>
                    <p className="text-xl font-bold font-mono text-primary mt-0.5">
                      {applications.filter((a) => a.status === "TAILORED").length}
                    </p>
                  </div>
                  <div className="card-luxury px-4 py-3.5">
                    <p className="text-[11px] font-medium text-outline">Queued / Ready in Feed</p>
                    <p className="text-xl font-bold font-mono text-tertiary mt-0.5">
                      {jobs.filter((j) => j.status !== "APPLIED").length}
                    </p>
                  </div>
                </div>

                {applications.length > 0 ? (
                  <div className="space-y-3">
                    {applications.map((app) => {
                      const screeningEntries = app.screening_answers
                        ? Object.entries(app.screening_answers)
                        : [];
                      const isApplied = app.status === "APPLIED";
                      return (
                        <div
                          key={app.id}
                          className="card-luxury p-5 space-y-3"
                        >
                          <div className="flex flex-wrap items-start justify-between gap-4">
                            <div className="space-y-1 min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="chip-luxury">{app.platform}</span>
                                <span className="text-xs font-mono text-primary font-semibold">
                                  {app.match_score}% match
                                </span>
                                <span
                                  className={`chip-luxury ${
                                    isApplied
                                      ? "bg-secondary/15 text-secondary border-secondary/35"
                                      : "bg-primary-container/15 text-primary border-primary/35"
                                  }`}
                                >
                                  {app.status}
                                </span>
                              </div>
                              <h5 className="font-semibold text-base text-on-surface">
                                {app.title}
                              </h5>
                              <p className="text-xs text-on-surface-variant">
                                {app.company} · {app.location || "Remote"} ({app.workplace_type || "Remote"})
                                {app.applied_at && (
                                  <span className="text-outline">
                                    {" "}· Applied {new Date(app.applied_at).toLocaleString()}
                                  </span>
                                )}
                              </p>
                            </div>

                            <div className="flex items-center gap-2 shrink-0">
                              {app.confirmation_token && (
                                <span className="text-[11px] font-mono text-outline bg-input-base px-2.5 py-1 rounded-lg border border-white/10">
                                  Ref: {app.confirmation_token}
                                </span>
                              )}
                              {app.apply_url && (
                                <a
                                  href={app.apply_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="btn-secondary py-1.5 px-3 text-xs"
                                >
                                  <span>Posting</span>
                                  <ExternalLink className="w-3.5 h-3.5 text-primary" />
                                </a>
                              )}
                            </div>
                          </div>

                          {(app.custom_cover_letter || screeningEntries.length > 0) && (
                            <details className="pt-2 border-t border-white/10 text-xs text-on-surface-variant">
                              <summary className="cursor-pointer font-medium text-primary hover:underline select-none">
                                Inspect Tailored Cover Letter
                                {screeningEntries.length > 0
                                  ? ` & ${screeningEntries.length} Screening Answers`
                                  : ""}
                              </summary>
                              <div className="mt-3 space-y-3">
                                {app.custom_cover_letter && (
                                  <pre className="whitespace-pre-wrap font-sans bg-input-base p-3.5 rounded-xl border border-white/10 text-on-surface-variant leading-relaxed">
                                    {app.custom_cover_letter}
                                  </pre>
                                )}
                                {screeningEntries.length > 0 && (
                                  <div className="space-y-2 bg-input-base p-3.5 rounded-xl border border-white/10">
                                    <div className="font-label-sm text-outline uppercase">
                                      Screening Q&amp;A Prepared
                                    </div>
                                    {screeningEntries.map(([q, a]) => (
                                      <div key={q}>
                                        <div className="font-semibold text-on-surface">{q}</div>
                                        <div className="text-on-surface-variant mt-0.5">
                                          {typeof a === "string" ? a : JSON.stringify(a)}
                                        </div>
                                      </div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            </details>
                          )}
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="card-luxury p-10 text-center space-y-3">
                    <div className="w-12 h-12 rounded-2xl bg-input-base border border-white/10 flex items-center justify-center mx-auto text-primary">
                      <Rocket className="w-5 h-5" />
                    </div>
                    <h4 className="font-headline-sm text-on-surface">
                      No Applications Recorded Yet
                    </h4>
                    <p className="font-body-sm text-on-surface-variant max-w-md mx-auto leading-relaxed">
                      Connect your portals or ingest jobs in the Job Feed, then click Auto-Apply to let the agent submit applications and track every confirmation here.
                    </p>
                  </div>
                )}
              </div>
            )}

            {/* Tab 2: Live Playwright Telemetry */}
            {activeTab === "telemetry" && (
              <TelemetryStage
                onStartRun={handleTriggerAutomationHunt}
                isRunning={hunting}
                discoveredJobs={
                  daemonStatus?.last_discovered_jobs ?? recentDiscovered
                }
                processedJobs={daemonStatus?.last_processed_jobs}
                queuedJobs={jobs}
              />
            )}

            {/* Tab 3: Master Profile Manager */}
            {activeTab === "profile" && (
              <ProfileView
                key={profile?.id || user?.id || "new-profile"}
                profile={profile}
                onSaveProfile={handleSaveProfile}
                onOpenPlatformModal={() => setShowPlatformModal(true)}
              />
            )}

            {/* Tab 5: SaaS Admin Control Center */}
            {activeTab === "admin" && user?.role === "admin" && (
              <AdminPanel onEntitlementsChanged={loadWorkspaceData} />
            )}

            {/* Tab 4: Real Application Pipeline CRM */}
            {activeTab === "analytics" && (
              <div className="space-y-8">
                {/* Metrics Grid */}
                <div className="card-luxury p-8">
                  <div className="flex flex-wrap items-center justify-between gap-4 mb-6 pb-6 border-b border-tertiary-accent/40">
                    <div>
                      <h3 className="font-headline-md text-on-surface flex items-center gap-3">
                        <BarChart3 className="w-6 h-6 text-primary-container" />
                        <span>Application Pipeline & Outcome CRM</span>
                      </h3>
                      <p className="font-body-sm text-on-surface-variant mt-1.5">
                        Real telemetry aggregated across LinkedIn, Greenhouse,
                        Lever, Upwork, and authenticated portals.
                      </p>
                    </div>

                    <button
                      onClick={handleTriggerAutomationHunt}
                      className="btn-primary"
                    >
                      <Rocket className="w-4 h-4" />
                      <span>Run Auto-Apply Queue</span>
                    </button>
                  </div>

                  {/* 4 Stat Cards */}
                  <div className="grid grid-cols-2 md:grid-cols-4 gap-4 pt-1">
                    <div className="bg-input-base border border-tertiary-accent/50 p-5 rounded-2xl shadow-sm">
                      <div className="font-label-sm text-outline">
                        Total Ingested Positions
                      </div>
                      <div className="text-3xl font-bold text-on-surface font-mono mt-2.5">
                        {analytics?.metrics?.total_jobs ?? jobs.length}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">
                        Available for matching
                      </div>
                    </div>

                    <div className="bg-input-base border border-tertiary-accent/50 p-5 rounded-2xl shadow-sm">
                      <div className="font-label-sm text-outline">
                        Auto-Applied Submissions
                      </div>
                      <div className="text-3xl font-bold text-primary font-mono mt-2.5">
                        {analytics?.metrics?.total_applications ?? 0}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">
                        Confirmed with ATS receipts
                      </div>
                    </div>

                    <div className="bg-input-base border border-tertiary-accent/50 p-5 rounded-2xl shadow-sm">
                      <div className="font-label-sm text-outline">
                        Interviews & Active Bids
                      </div>
                      <div className="text-3xl font-bold text-primary-container font-mono mt-2.5">
                        {analytics?.metrics?.interviews_count ?? 0}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">
                        Conversion: {analytics?.metrics?.interview_rate ?? "0%"}
                      </div>
                    </div>

                    <div className="bg-input-base border border-tertiary-accent/50 p-5 rounded-2xl shadow-sm">
                      <div className="font-label-sm text-outline">
                        Avg Candidate Fit Score
                      </div>
                      <div className="text-3xl font-bold text-secondary font-mono mt-2.5">
                        {analytics?.metrics?.avg_match_score ?? "0%"}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">
                        Via vector semantic matching
                      </div>
                    </div>
                  </div>
                </div>

                {/* Pipeline Stages Breakdown */}
                {analytics && analytics.pipeline_stages && (
                  <div className="card-luxury p-8">
                    <h4 className="font-headline-sm text-on-surface mb-5">
                      Requisition Lifecycle Funnel
                    </h4>
                    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3.5">
                      {analytics.pipeline_stages.map((stage, idx) => (
                        <div
                          key={idx}
                          className="bg-input-base border border-tertiary-accent/40 p-4 rounded-2xl text-center"
                        >
                          <div className="font-label-sm text-outline truncate">
                            {stage.stage}
                          </div>
                          <div
                            className="text-2xl font-bold font-mono mt-2"
                            style={{ color: stage.color || "var(--primary)" }}
                          >
                            {stage.count}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Platform Performance Table */}
                {analytics &&
                  analytics.platform_performance &&
                  analytics.platform_performance.length > 0 && (
                    <div className="card-luxury p-8">
                      <h4 className="font-headline-sm text-on-surface mb-5">
                        Submission Breakdown by Platform
                      </h4>
                      <div className="overflow-x-auto">
                        <table className="w-full text-left font-body-sm">
                          <thead>
                            <tr className="border-b border-tertiary-accent/40 text-outline font-label-sm">
                              <th className="py-3.5 px-4">Platform</th>
                              <th className="py-3.5 px-4">
                                Applications Submitted
                              </th>
                              <th className="py-3.5 px-4">
                                Interviews Generated
                              </th>
                              <th className="py-3.5 px-4">
                                Interview Success Rate
                              </th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-tertiary-accent/25">
                            {analytics.platform_performance.map((p, idx) => (
                              <tr
                                key={idx}
                                className="hover:bg-surface-bright/30 transition-colors"
                              >
                                <td className="py-3.5 px-4 font-semibold text-on-surface">
                                  {p.platform}
                                </td>
                                <td className="py-3.5 px-4 text-on-surface-variant font-mono">
                                  {p.applied}
                                </td>
                                <td className="py-3.5 px-4 text-primary font-mono">
                                  {p.interviews}
                                </td>
                                <td className="py-3.5 px-4 text-primary-container font-mono">
                                  {p.success_rate}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}

                {/* Agent Applications & Tailored Drafts */}
                {applications.length > 0 ? (
                  <div className="card-luxury p-8 space-y-5">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <h4 className="font-headline-sm text-on-surface flex items-center gap-2.5">
                        <CheckCircle2 className="w-5 h-5 text-primary-container" />
                        <span>
                          Agent Applications &amp; Tailored Drafts (
                          {applications.length})
                        </span>
                      </h4>
                      <span className="font-label-sm text-outline">
                        Latest recorded submissions &amp; cover letter drafts
                      </span>
                    </div>

                    <div className="space-y-3">
                      {applications.map((app) => {
                        const screeningEntries = app.screening_answers
                          ? Object.entries(app.screening_answers)
                          : [];

                        return (
                          <div
                            key={app.id}
                            className="bg-input-base border border-tertiary-accent/50 rounded-2xl p-5 space-y-3"
                          >
                            <div className="flex flex-wrap items-start justify-between gap-4">
                              <div className="space-y-1 min-w-0">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="chip-luxury">
                                    {app.platform}
                                  </span>
                                  <span className="text-xs font-mono text-primary font-semibold">
                                    {app.match_score}% match
                                  </span>
                                  <span className="chip-luxury bg-primary-container/15 text-primary-container border-primary-container/40">
                                    {app.status}
                                  </span>
                                </div>
                                <h5 className="font-semibold text-base text-on-surface">
                                  {app.title}
                                </h5>
                                <p className="text-xs text-on-surface-variant">
                                  {app.company} · {app.location} (
                                  {app.workplace_type})
                                  {app.applied_at && (
                                    <span className="text-outline">
                                      {" "}
                                      ·{" "}
                                      {new Date(
                                        app.applied_at,
                                      ).toLocaleString()}
                                    </span>
                                  )}
                                </p>
                              </div>

                              <div className="flex items-center gap-2 shrink-0">
                                {app.confirmation_token && (
                                  <span className="text-[11px] font-mono text-outline bg-surface-container px-2.5 py-1 rounded-lg border border-tertiary-accent/30">
                                    Ref: {app.confirmation_token}
                                  </span>
                                )}
                                {app.apply_url && (
                                  <a
                                    href={app.apply_url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                    className="btn-secondary py-1.5 px-3 text-xs"
                                  >
                                    <span>Posting</span>
                                    <ExternalLink className="w-3.5 h-3.5 text-primary" />
                                  </a>
                                )}
                              </div>
                            </div>

                            {(app.custom_cover_letter ||
                              screeningEntries.length > 0) && (
                              <details className="pt-2 border-t border-tertiary-accent/25 text-xs text-on-surface-variant">
                                <summary className="cursor-pointer font-medium text-primary hover:text-primary-container select-none">
                                  Inspect AI Proposal / Cover Letter
                                  {screeningEntries.length > 0
                                    ? ` & ${screeningEntries.length} Screening Answers`
                                    : ""}
                                </summary>
                                <div className="mt-3 space-y-3">
                                  {app.custom_cover_letter && (
                                    <pre className="whitespace-pre-wrap font-sans bg-surface-container-low p-3.5 rounded-xl border border-tertiary-accent/30 text-on-surface-variant leading-relaxed">
                                      {app.custom_cover_letter}
                                    </pre>
                                  )}
                                  {screeningEntries.length > 0 && (
                                    <div className="space-y-2 bg-surface-container-low p-3.5 rounded-xl border border-tertiary-accent/30">
                                      <div className="font-label-sm text-outline uppercase">
                                        Screening Q&amp;A Prepared
                                      </div>
                                      {screeningEntries.map(([q, a]) => (
                                        <div key={q}>
                                          <div className="font-semibold text-on-surface">
                                            {q}
                                          </div>
                                          <div className="text-on-surface-variant mt-0.5">
                                            {typeof a === "string"
                                              ? a
                                              : JSON.stringify(a)}
                                          </div>
                                        </div>
                                      ))}
                                    </div>
                                  )}
                                </div>
                              </details>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ) : (
                  <div className="card-luxury p-10 text-center space-y-4">
                    <div className="w-12 h-12 rounded-2xl bg-input-base border border-tertiary-accent/60 flex items-center justify-center mx-auto text-primary-container">
                      <Building className="w-5 h-5" />
                    </div>
                    <h4 className="font-headline-sm text-on-surface">
                      No Application Records Yet
                    </h4>
                    <p className="font-body-sm text-on-surface-variant max-w-md mx-auto leading-relaxed">
                      Once you click Auto-Apply or trigger an autonomous cycle,
                      submitted applications, tailored cover letters, and
                      screening Q&amp;A will appear here.
                    </p>
                    <div className="pt-1">
                      <button
                        onClick={() => handleTabChange("jobs")}
                        className="btn-primary"
                      >
                        <span>Explore Job Feed</span>
                        <ArrowUpRight className="w-4 h-4" />
                      </button>
                    </div>
                  </div>
                )}

                {/* Specific Discovered & Matched Jobs in Pipeline */}
                {jobs.length > 0 && (
                  <div className="card-luxury p-8 space-y-5">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <h4 className="font-headline-sm text-on-surface flex items-center gap-2.5">
                        <Sparkles className="w-5 h-5 text-primary" />
                        <span>
                          Jobs Found &amp; Ranked by Agent ({jobs.length})
                        </span>
                      </h4>
                      <span className="font-label-sm text-outline">
                        Showing top {Math.min(15, jobs.length)} discovered roles
                        sorted by fit score
                      </span>
                    </div>

                    <div className="overflow-x-auto">
                      <table className="w-full text-left font-body-sm">
                        <thead>
                          <tr className="border-b border-tertiary-accent/40 text-outline font-label-sm">
                            <th className="py-3 px-4">Role &amp; Company</th>
                            <th className="py-3 px-4">Platform</th>
                            <th className="py-3 px-4">Match Fit</th>
                            <th className="py-3 px-4">Status</th>
                            <th className="py-3 px-4 text-right">Actions</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-tertiary-accent/25">
                          {jobs.slice(0, 15).map((job) => (
                            <tr
                              key={job.id}
                              className="hover:bg-surface-bright/30 transition-colors"
                            >
                              <td className="py-3 px-4 max-w-md">
                                <div className="font-semibold text-on-surface">
                                  {job.title}
                                </div>
                                <div className="text-xs text-on-surface-variant">
                                  {job.company} · {job.location} (
                                  {job.workplace_type})
                                </div>
                                {job.match_reason && (
                                  <div className="text-[11px] text-outline mt-0.5 line-clamp-1">
                                    {job.match_reason}
                                  </div>
                                )}
                              </td>
                              <td className="py-3 px-4">
                                <span className="chip-luxury">
                                  {job.platform}
                                </span>
                              </td>
                              <td className="py-3 px-4 font-mono text-primary font-semibold">
                                {job.match_score}%
                              </td>
                              <td className="py-3 px-4 font-mono text-xs text-outline">
                                {job.status}
                              </td>
                              <td className="py-3 px-4">
                                <div className="flex items-center justify-end gap-2">
                                  <button
                                    type="button"
                                    onClick={() => handleAutoApply(job, false)}
                                    className="btn-primary py-1 px-2.5 text-[11px]"
                                  >
                                    Auto-Apply
                                  </button>
                                  {job.apply_url && (
                                    <a
                                      href={job.apply_url}
                                      target="_blank"
                                      rel="noopener noreferrer"
                                      className="btn-secondary py-1 px-2.5 text-[11px]"
                                      title="Open Job Posting"
                                    >
                                      <ExternalLink className="w-3.5 h-3.5 text-primary" />
                                    </a>
                                  )}
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            )}
          </>
        )}
      </main>

      {/* Cloud Autonomous Hunter Settings Modal */}
      {showDaemonModal && (
        <DaemonSettingsModal
          status={daemonStatus}
          onClose={() => setShowDaemonModal(false)}
          onToggle={handleToggleDaemon}
          onTriggerNow={handleTriggerAutomationHunt}
        />
      )}

      {/* Connected Platforms Management Modal */}
      {showPlatformModal && (
        <PlatformModal
          platforms={platforms}
          extensionToken={user?.extension_token}
          onRotateExtensionToken={handleRotateExtensionToken}
          onSyncPortalsToMaster={handleSyncPortalsToMaster}
          syncingPortals={syncingPortals}
          syncLogs={syncLogs}
          onClose={() => setShowPlatformModal(false)}
          onConnect={handleConnectPlatform}
          onDisconnect={handleDisconnectPlatform}
          onSync={handleSyncPlatforms}
          onFetchPortalJobs={async (platformKey, portalName) => {
            const kw = profile?.target_roles?.[0] || profile?.headline || "";
            const res = await API.triggerScrape(kw, platformKey, profile?.freshness_preference || "3d");
            const [updatedPlatforms, refreshedJobs] = await Promise.all([
              API.getPlatforms().catch(() => []),
              API.getJobs().catch(() => []),
            ]);
            if (updatedPlatforms.length > 0) setPlatforms(updatedPlatforms);
            if (refreshedJobs.length > 0) setJobs(refreshedJobs);
            const matched = res.details?.ingested_jobs || [];
            if (matched.length > 0) setRecentDiscovered(matched);
            return {
              jobs: matched,
              message: res.message || `Synced jobs from ${portalName}.`,
            };
          }}
          onViewMatchedJobs={(matched) => {
            setRecentDiscovered(matched);
            setActiveTab("jobs");
          }}
          onRefresh={async () => {
            const [updatedPlatforms, logsData] = await Promise.all([
              API.getPlatforms().catch(() => []),
              API.getSyncLogs().catch(() => []),
            ]);
            setPlatforms(updatedPlatforms);
            setSyncLogs(logsData);
          }}
          syncing={syncing}
        />
      )}

      {/* Interview / Freelance Proposal Dossier Modal */}
      {interviewJob && (
        <InterviewModal
          job={interviewJob}
          prepData={interviewPrepData}
          onClose={() => setInterviewJob(null)}
        />
      )}
    </div>
  );
}
