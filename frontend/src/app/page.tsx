'use client';

import React, { useState, useEffect } from 'react';
import { Navbar } from '../components/Navbar';
import { JobFeed } from '../components/JobFeed';
import { TelemetryStage } from '../components/TelemetryStage';
import { ProfileView } from '../components/ProfileView';
import { DaemonSettingsModal } from '../components/DaemonSettingsModal';
import { InterviewModal } from '../components/InterviewModal';
import { PlatformModal } from '../components/PlatformModal';
import { API } from '../services/api';
import { CandidateProfile, JobListing, DaemonStatus, LLMConfig, PlatformConnection, AnalyticsOverview, InterviewPrepData } from '../types';
import { BarChart3, Rocket, Building, ArrowUpRight } from 'lucide-react';

export default function Home() {
  const [activeTab, setActiveTab] = useState<'jobs' | 'profile' | 'telemetry' | 'analytics'>('jobs');
  const [profile, setProfile] = useState<CandidateProfile | null>(null);
  const [jobs, setJobs] = useState<JobListing[]>([]);
  const [platforms, setPlatforms] = useState<PlatformConnection[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);
  const [daemonStatus, setDaemonStatus] = useState<DaemonStatus | null>(null);
  const [llmConfig, setLLMConfig] = useState<LLMConfig | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [syncing, setSyncing] = useState<boolean>(false);
  const [scraping, setScraping] = useState<boolean>(false);
  const [hunting, setHunting] = useState<boolean>(false);
  const [showDaemonModal, setShowDaemonModal] = useState<boolean>(false);
  const [showPlatformModal, setShowPlatformModal] = useState<boolean>(false);
  const [interviewJob, setInterviewJob] = useState<JobListing | null>(null);
  const [interviewPrepData, setInterviewPrepData] = useState<InterviewPrepData | null>(null);

  useEffect(() => {
    let ignore = false;

    async function fetchData() {
      try {
        const [profData, jobsData, dStatus, lConfig, platData, analyticsData] = await Promise.all([
          API.getProfile().catch(() => null),
          API.getJobs().catch(() => []),
          API.getDaemonStatus().catch(() => null),
          API.getLLMConfig().catch(() => null),
          API.getPlatforms().catch(() => []),
          API.getAnalytics().catch(() => null)
        ]);

        if (!ignore) {
          setProfile(profData);
          setJobs(jobsData || []);
          setDaemonStatus(dStatus);
          setLLMConfig(lConfig);
          setPlatforms(platData || []);
          setAnalytics(analyticsData);
          setLoading(false);
        }
      } catch (err) {
        console.error('Error loading initial data:', err);
        if (!ignore) {
          setLoading(false);
        }
      }
    }

    fetchData();

    return () => {
      ignore = true;
    };
  }, []);

  const handleSyncPlatforms = async () => {
    setSyncing(true);
    try {
      const res = await API.syncPlatforms();
      const updatedPlatforms = await API.getPlatforms();
      setPlatforms(updatedPlatforms);
      alert(res.message);
    } catch {
      alert('Error syncing platforms.');
    } finally {
      setSyncing(false);
    }
  };

  const handleConnectPlatform = async (data: { platform_key: string; session_cookie?: string; username?: string; password?: string; api_key?: string }) => {
    try {
      await API.connectPlatform(data);
      const updated = await API.getPlatforms();
      setPlatforms(updated);
    } catch (err) {
      console.error('Failed to connect platform:', err);
    }
  };

  const handleDisconnectPlatform = async (platform_key: string) => {
    try {
      await API.disconnectPlatform(platform_key);
      const updated = await API.getPlatforms();
      setPlatforms(updated);
    } catch (err) {
      console.error('Failed to disconnect platform:', err);
    }
  };

  const handleSaveProfile = async (updated: CandidateProfile) => {
    try {
      const res = await API.updateProfile(updated);
      if (res.profile) setProfile(res.profile);
      const [refreshedJobs, refreshedAnalytics] = await Promise.all([
        API.getJobs(),
        API.getAnalytics()
      ]);
      setJobs(refreshedJobs);
      setAnalytics(refreshedAnalytics);
    } catch (err) {
      console.error('Failed to update profile:', err);
    }
  };

  const handleScrapeJobs = async (keyword: string, platform?: string) => {
    setScraping(true);
    try {
      await API.triggerScrape(keyword, platform);
      const refreshedJobs = await API.getJobs();
      setJobs(refreshedJobs);
      const refreshedAnalytics = await API.getAnalytics();
      setAnalytics(refreshedAnalytics);
    } catch (err) {
      console.error('Error scraping positions:', err);
    } finally {
      setScraping(false);
    }
  };

  const handleAutoApply = async (job: JobListing, reviewMode: boolean) => {
    setActiveTab('telemetry');
    try {
      await API.startAutoApply([job.id], reviewMode);
    } catch (err) {
      console.error('Failed to start auto-apply:', err);
    }
  };

  const handleTriggerAutomationHunt = async () => {
    setHunting(true);
    setActiveTab('telemetry');
    try {
      await API.triggerDaemonCycle();
      const [refreshedJobs, refreshedAnalytics, refreshedDaemon] = await Promise.all([
        API.getJobs(),
        API.getAnalytics(),
        API.getDaemonStatus()
      ]);
      setJobs(refreshedJobs);
      setAnalytics(refreshedAnalytics);
      setDaemonStatus(refreshedDaemon);
    } catch (err) {
      console.error('Failed to trigger hunting cycle:', err);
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
      console.error('Error fetching interview prep:', e);
    }
  };

  const handleToggleDaemon = async (enable: boolean) => {
    try {
      await API.toggleDaemon(enable);
      const refreshedStatus = await API.getDaemonStatus();
      setDaemonStatus(refreshedStatus);
    } catch (err) {
      console.error('Error toggling daemon:', err);
    }
  };

  const connectedPlatformsCount = platforms.filter(p => p.is_connected).length;

  return (
    <div className="min-h-screen bg-surface text-on-surface flex flex-col font-sans selection:bg-primary-container selection:text-neutral-dark">
      <Navbar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        daemonStatus={daemonStatus}
        llmConfig={llmConfig}
        onOpenDaemonSettings={() => setShowDaemonModal(true)}
        onOpenPlatformModal={() => setShowPlatformModal(true)}
        connectedCount={connectedPlatformsCount}
        onTriggerHunt={handleTriggerAutomationHunt}
        isHunting={hunting}
      />

      {/* Main Container - Desktop 1200px+ 1360px max centered width with 3rem margins */}
      <main className="flex-1 max-w-[1360px] w-full mx-auto px-5 sm:px-8 lg:px-12 py-8">
        {loading ? (
          <div className="flex flex-col items-center justify-center h-72 text-on-surface-variant space-y-4">
            <div className="w-10 h-10 border-2 border-primary-container border-t-transparent rounded-full animate-spin" />
            <span className="font-label-sm text-outline tracking-widest">
              Connecting to HuntFlow Autonomous Core & Vector Storage...
            </span>
          </div>
        ) : (
          <>
            {/* Tab 1: Job Feed & Real-time Discovery */}
            {activeTab === 'jobs' && (
              <JobFeed
                jobs={jobs}
                onAutoApply={handleAutoApply}
                onOpenInterviewPrep={handleOpenInterviewPrep}
                onScrapeJobs={handleScrapeJobs}
                scraping={scraping}
                onTriggerHunt={handleTriggerAutomationHunt}
              />
            )}

            {/* Tab 2: Live Playwright Telemetry */}
            {activeTab === 'telemetry' && (
              <TelemetryStage
                onStartRun={handleTriggerAutomationHunt}
                isRunning={hunting}
              />
            )}

            {/* Tab 3: Master Profile Manager */}
            {activeTab === 'profile' && (
              <ProfileView
                key={profile?.id || 'new-profile'}
                profile={profile}
                onSaveProfile={handleSaveProfile}
                onOpenPlatformModal={() => setShowPlatformModal(true)}
              />
            )}

            {/* Tab 4: Real Application Pipeline CRM */}
            {activeTab === 'analytics' && (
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
                        Real telemetry aggregated across LinkedIn, Greenhouse, Lever, Upwork, and authenticated portals.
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
                      <div className="font-label-sm text-outline">Total Ingested Positions</div>
                      <div className="text-3xl font-bold text-on-surface font-mono mt-2.5">
                        {analytics?.metrics?.total_jobs ?? jobs.length}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">Available for matching</div>
                    </div>

                    <div className="bg-input-base border border-tertiary-accent/50 p-5 rounded-2xl shadow-sm">
                      <div className="font-label-sm text-outline">Auto-Applied Submissions</div>
                      <div className="text-3xl font-bold text-primary font-mono mt-2.5">
                        {analytics?.metrics?.total_applications ?? 0}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">Confirmed with ATS receipts</div>
                    </div>

                    <div className="bg-input-base border border-tertiary-accent/50 p-5 rounded-2xl shadow-sm">
                      <div className="font-label-sm text-outline">Interviews & Active Bids</div>
                      <div className="text-3xl font-bold text-primary-container font-mono mt-2.5">
                        {analytics?.metrics?.interviews_count ?? 0}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">
                        Conversion: {analytics?.metrics?.interview_rate ?? '0%'}
                      </div>
                    </div>

                    <div className="bg-input-base border border-tertiary-accent/50 p-5 rounded-2xl shadow-sm">
                      <div className="font-label-sm text-outline">Avg Candidate Fit Score</div>
                      <div className="text-3xl font-bold text-secondary font-mono mt-2.5">
                        {analytics?.metrics?.avg_match_score ?? '0%'}
                      </div>
                      <div className="font-body-sm text-on-surface-variant/70 mt-1">Via vector semantic matching</div>
                    </div>
                  </div>
                </div>

                {/* Pipeline Stages Breakdown */}
                {analytics && analytics.pipeline_stages && (
                  <div className="card-luxury p-8">
                    <h4 className="font-headline-sm text-on-surface mb-5">Requisition Lifecycle Funnel</h4>
                    <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-6 gap-3.5">
                      {analytics.pipeline_stages.map((stage, idx) => (
                        <div key={idx} className="bg-input-base border border-tertiary-accent/40 p-4 rounded-2xl text-center">
                          <div className="font-label-sm text-outline truncate">{stage.stage}</div>
                          <div className="text-2xl font-bold font-mono mt-2" style={{ color: stage.color || 'var(--primary)' }}>
                            {stage.count}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* Platform Performance Table or Empty Guidance */}
                {analytics && analytics.platform_performance && analytics.platform_performance.length > 0 ? (
                  <div className="card-luxury p-8">
                    <h4 className="font-headline-sm text-on-surface mb-5">Submission Breakdown by Platform</h4>
                    <div className="overflow-x-auto">
                      <table className="w-full text-left font-body-sm">
                        <thead>
                          <tr className="border-b border-tertiary-accent/40 text-outline font-label-sm">
                            <th className="py-3.5 px-4">Platform</th>
                            <th className="py-3.5 px-4">Applications Submitted</th>
                            <th className="py-3.5 px-4">Interviews Generated</th>
                            <th className="py-3.5 px-4">Interview Success Rate</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-tertiary-accent/25">
                          {analytics.platform_performance.map((p, idx) => (
                            <tr key={idx} className="hover:bg-surface-bright/30 transition-colors">
                              <td className="py-3.5 px-4 font-semibold text-on-surface">{p.platform}</td>
                              <td className="py-3.5 px-4 text-on-surface-variant font-mono">{p.applied}</td>
                              <td className="py-3.5 px-4 text-primary font-mono">{p.interviews}</td>
                              <td className="py-3.5 px-4 text-primary-container font-mono">{p.success_rate}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : (
                  <div className="card-luxury p-12 text-center space-y-4">
                    <div className="w-14 h-14 rounded-2xl bg-input-base border border-tertiary-accent/60 flex items-center justify-center mx-auto text-primary-container">
                      <Building className="w-6 h-6" />
                    </div>
                    <h4 className="font-headline-sm text-on-surface">No Application Records Yet</h4>
                    <p className="font-body-sm text-on-surface-variant max-w-md mx-auto leading-relaxed">
                      All metrics update in real-time. Once you connect portals and trigger your first autonomous hunt, submissions and interview stages will be tracked here.
                    </p>
                    <div className="pt-2">
                      <button
                        onClick={() => setActiveTab('jobs')}
                        className="btn-primary"
                      >
                        <span>Explore Job Feed</span>
                        <ArrowUpRight className="w-4 h-4" />
                      </button>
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
          onClose={() => setShowPlatformModal(false)}
          onConnect={handleConnectPlatform}
          onDisconnect={handleDisconnectPlatform}
          onSync={handleSyncPlatforms}
          onRefresh={async () => setPlatforms(await API.getPlatforms())}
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
