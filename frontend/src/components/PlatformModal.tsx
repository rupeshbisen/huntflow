'use client';

import React, { useState } from 'react';
import {
  X,
  Globe2,
  CheckCircle2,
  RefreshCw,
  Key,
  Puzzle,
  Lock,
  ExternalLink,
  CloudLightning,
  Copy,
  Check,
  UploadCloud,
} from 'lucide-react';
import { DiscoveredJobSummary, PlatformConnection, PortalSyncLogItem } from '../types';

interface PlatformModalProps {
  platforms: PlatformConnection[];
  extensionToken?: string | null;
  onRotateExtensionToken?: () => Promise<void>;
  onSyncPortalsToMaster?: () => Promise<void>;
  syncingPortals?: boolean;
  syncLogs?: PortalSyncLogItem[];
  onClose: () => void;
  onConnect: (data: { platform_key: string; session_cookie?: string; username?: string; password?: string; api_key?: string }) => Promise<{
    matched_jobs?: DiscoveredJobSummary[];
    discovery_message?: string;
    jobs_matched_count?: number;
  } | void>;
  onDisconnect: (platform_key: string) => Promise<void>;
  onSync: () => Promise<void>;
  onRefresh?: () => Promise<void>;
  onFetchPortalJobs?: (platformKey: string, portalName: string) => Promise<{
    jobs?: DiscoveredJobSummary[];
    message?: string;
  } | void>;
  onViewMatchedJobs?: (jobs: DiscoveredJobSummary[]) => void;
  syncing: boolean;
}

export const PlatformModal: React.FC<PlatformModalProps> = ({
  platforms,
  extensionToken,
  onRotateExtensionToken,
  onSyncPortalsToMaster,
  syncingPortals = false,
  syncLogs = [],
  onClose,
  onConnect,
  onDisconnect,
  onSync,
  onRefresh,
  onFetchPortalJobs,
  onViewMatchedJobs,
  syncing,
}) => {
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [authMode, setAuthMode] = useState<'extension' | 'cookie'>('extension');
  const [cookieVal, setCookieVal] = useState<string>('');
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [fetchingKey, setFetchingKey] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [copiedUrl, setCopiedUrl] = useState<boolean>(false);
  const [copiedToken, setCopiedToken] = useState<boolean>(false);
  const [rotatingToken, setRotatingToken] = useState<boolean>(false);
  const [connectNotice, setConnectNotice] = useState<{
    message: string;
    jobs: DiscoveredJobSummary[];
  } | null>(null);

  const handleOpenConfig = (p: PlatformConnection) => {
    setSelectedKey(p.platform_key);
    setAuthMode(p.auth_type === 'api_key' ? 'cookie' : 'extension');
    setCookieVal('');
  };

  const handleManualSave = async (platform_key: string) => {
    setSavingKey(platform_key);
    try {
      const res = await onConnect({
        platform_key,
        session_cookie: cookieVal,
        api_key: cookieVal,
      });
      setSelectedKey(null);
      if (res && (res.discovery_message || (res.matched_jobs && res.matched_jobs.length > 0))) {
        setConnectNotice({
          message: res.discovery_message || `Found ${res.matched_jobs?.length || 0} matching jobs.`,
          jobs: res.matched_jobs || [],
        });
      }
    } finally {
      setSavingKey(null);
    }
  };

  const handleRefreshStatus = async () => {
    if (!onRefresh) return;
    setRefreshing(true);
    try {
      await onRefresh();
    } finally {
      setRefreshing(false);
    }
  };

  const handleFetchPortal = async (p: PlatformConnection) => {
    if (!onFetchPortalJobs) return;
    setFetchingKey(p.platform_key);
    try {
      const res = await onFetchPortalJobs(p.platform_key, p.name);
      if (res) {
        setConnectNotice({
          message: res.message || `Synced jobs from ${p.name}.`,
          jobs: res.jobs || [],
        });
      }
    } finally {
      setFetchingKey(null);
    }
  };

  const handleCopyApiUrl = () => {
    const apiUrl = `${window.location.protocol}//${window.location.hostname}:8000`;
    navigator.clipboard?.writeText(apiUrl);
    setCopiedUrl(true);
    setTimeout(() => setCopiedUrl(false), 2000);
  };

  const handleCopyToken = () => {
    if (!extensionToken) return;
    navigator.clipboard?.writeText(extensionToken);
    setCopiedToken(true);
    setTimeout(() => setCopiedToken(false), 2000);
  };

  const handleRotateToken = async () => {
    if (!onRotateExtensionToken) return;
    setRotatingToken(true);
    try {
      await onRotateExtensionToken();
    } finally {
      setRotatingToken(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 modal-curtain">
      <div className="modal-surface p-6 max-w-2xl w-full max-h-[90vh] flex flex-col justify-between space-y-4">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-white/10 pb-3.5">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-input-base border border-white/10 text-primary">
              <Globe2 className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-headline-sm text-on-surface">Dynamic Portals &amp; Master Profile Sync</h3>
              <p className="font-body-sm text-on-surface-variant text-xs">
                Portals, feature flags, and session state loaded dynamically from PostgreSQL
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-outline hover:text-on-surface hover:bg-white/5 transition-all cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* 3-Step Portal Sync Flow Guide */}
        <div className="grid grid-cols-3 gap-2 text-[11px] bg-surface-container-low p-2.5 rounded-xl border border-white/10">
          <div className="flex items-center gap-1.5 text-on-surface-variant">
            <span className="w-4 h-4 rounded-full bg-primary/20 text-primary font-mono text-[10px] flex items-center justify-center shrink-0">1</span>
            <span className="truncate">Connect via Extension or Cookie</span>
          </div>
          <div className="flex items-center gap-1.5 text-on-surface-variant">
            <span className="w-4 h-4 rounded-full bg-primary/20 text-primary font-mono text-[10px] flex items-center justify-center shrink-0">2</span>
            <span className="truncate">Click Fetch Jobs to match profile</span>
          </div>
          <div className="flex items-center gap-1.5 text-on-surface-variant">
            <span className="w-4 h-4 rounded-full bg-secondary/20 text-secondary font-mono text-[10px] flex items-center justify-center shrink-0">3</span>
            <span className="truncate">Auto-Apply or Sync Profile</span>
          </div>
        </div>

        {/* Extension Pairing Token Card */}
        {extensionToken && (
          <div className="p-3.5 rounded-xl bg-input-base border border-primary/25 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="space-y-0.5 min-w-0">
              <div className="font-semibold text-on-surface flex items-center gap-1.5">
                <Puzzle className="w-3.5 h-3.5 text-primary" />
                <span>Chrome Companion Pairing Token</span>
              </div>
              <div className="font-mono text-[11px] text-outline truncate max-w-xs">
                {extensionToken}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button type="button" onClick={handleCopyToken} className="btn-secondary py-1.5 px-2.5 text-xs">
                {copiedToken ? <Check className="w-3.5 h-3.5 text-secondary" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copiedToken ? 'Copied' : 'Copy Token'}</span>
              </button>
              {onRotateExtensionToken && (
                <button
                  type="button"
                  onClick={() => void handleRotateToken()}
                  disabled={rotatingToken}
                  className="btn-secondary py-1.5 px-2.5 text-xs"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${rotatingToken ? 'animate-spin' : ''}`} />
                  <span>Rotate</span>
                </button>
              )}
            </div>
          </div>
        )}

        {/* Connect Discovery Banner */}
        {connectNotice && (
          <div className="p-3.5 rounded-xl bg-secondary/10 border border-secondary/35 flex flex-wrap items-center justify-between gap-3 text-xs">
            <div className="space-y-0.5 min-w-0">
              <div className="font-semibold text-secondary flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 shrink-0" />
                <span>{connectNotice.message}</span>
              </div>
            </div>
            {connectNotice.jobs.length > 0 && onViewMatchedJobs && (
              <button
                type="button"
                onClick={() => {
                  onViewMatchedJobs(connectNotice.jobs);
                  onClose();
                }}
                className="btn-primary py-1.5 px-3 text-xs shrink-0"
              >
                View {connectNotice.jobs.length} Matches &amp; Apply
              </button>
            )}
          </div>
        )}

        {/* Dynamic Portals List */}
        <div className="overflow-y-auto terminal-scroll pr-1.5 space-y-2.5 flex-1">
          {platforms.map((p) => {
            const isPublicAts = p.auth_type === 'public_ats';
            const hasAccess = p.has_access !== false;
            const isSelected = selectedKey === p.platform_key;
            const isSaving = savingKey === p.platform_key;

            return (
              <div
                key={p.platform_key}
                className={`p-3.5 rounded-xl border transition-all ${
                  !hasAccess
                    ? 'bg-input-base/40 border-white/[0.06] opacity-75'
                    : p.is_connected || isPublicAts
                      ? 'bg-input-base border-primary/35'
                      : 'bg-input-base/75 border-white/10'
                }`}
              >
                <div className="flex items-center justify-between gap-3">
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={`w-2.5 h-2.5 rounded-full shrink-0 ${
                        !hasAccess
                          ? 'bg-outline/40'
                          : p.is_connected || isPublicAts
                            ? 'bg-secondary'
                            : 'bg-outline'
                      }`}
                    />
                    <div className="min-w-0">
                      <div className="font-semibold text-sm text-on-surface flex flex-wrap items-center gap-2">
                        <span>{p.name}</span>
                        <span className="chip-luxury text-[10px] py-0 px-1.5 font-mono">
                          T{p.min_tier_level ?? 1}
                        </span>
                        {!hasAccess ? (
                          <span className="inline-flex items-center gap-1 chip-luxury text-[10px] py-0 px-2 bg-error/10 border-error/30 text-error">
                            <Lock className="w-2.5 h-2.5" />
                            <span>{p.locked_reason || 'Locked'}</span>
                          </span>
                        ) : isPublicAts ? (
                          <span className="chip-luxury text-[10px] py-0 px-2 bg-secondary/10 border-secondary/35 text-secondary">
                            24/7 Cloud Ready
                          </span>
                        ) : p.is_connected ? (
                          <span className="chip-luxury text-[10px] py-0 px-2 bg-secondary/10 border-secondary/35 text-secondary">
                            Connected ({p.profile_sync_status})
                          </span>
                        ) : (
                          <span className="chip-luxury text-[10px] py-0 px-2">Disconnected</span>
                        )}
                        {(p.matched_jobs_count ?? 0) > 0 && (
                          <span className="chip-luxury text-[10px] py-0 px-2 bg-primary-container/15 border-primary/30 text-primary font-mono">
                            {p.matched_jobs_count} matches
                          </span>
                        )}
                      </div>

                      <div className="text-[11px] text-outline mt-0.5 truncate">
                        {isPublicAts
                          ? 'Public ATS API & career form · Zero cookies required'
                          : p.last_profile_synced_at
                            ? `Profile synced: ${new Date(p.last_profile_synced_at).toLocaleString()}`
                            : p.last_synced_at
                              ? `Session synced: ${new Date(p.last_synced_at).toLocaleDateString()}`
                              : 'Pair Chrome Companion token or paste session cookie'}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    {!hasAccess ? (
                      <span className="text-[11px] font-mono text-outline px-2.5 py-1 rounded-lg bg-white/5 border border-white/10">
                        Plan Locked
                      </span>
                    ) : isPublicAts ? (
                      <div className="flex items-center gap-1.5">
                        {onFetchPortalJobs && p.supports_scraping !== false && (
                          <button
                            type="button"
                            onClick={() => void handleFetchPortal(p)}
                            disabled={fetchingKey === p.platform_key}
                            className="btn-secondary py-1.5 px-2.5 text-xs"
                          >
                            <RefreshCw className={`w-3 h-3 text-primary ${fetchingKey === p.platform_key ? 'animate-spin' : ''}`} />
                            <span>{fetchingKey === p.platform_key ? 'Fetching...' : 'Fetch Jobs'}</span>
                          </button>
                        )}
                        <span className="text-[11px] font-mono text-secondary px-2.5 py-1 rounded-lg bg-secondary/10 border border-secondary/30">
                          Active
                        </span>
                      </div>
                    ) : p.is_connected ? (
                      <div className="flex items-center gap-1.5">
                        {onFetchPortalJobs && p.supports_scraping !== false && (
                          <button
                            type="button"
                            onClick={() => void handleFetchPortal(p)}
                            disabled={fetchingKey === p.platform_key}
                            className="btn-primary py-1.5 px-2.5 text-xs"
                          >
                            <RefreshCw className={`w-3 h-3 ${fetchingKey === p.platform_key ? 'animate-spin' : ''}`} />
                            <span>{fetchingKey === p.platform_key ? 'Syncing...' : 'Fetch Jobs'}</span>
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => void onDisconnect(p.platform_key)}
                          className="btn-secondary py-1.5 px-3 text-xs text-error border-error/30"
                        >
                          Disconnect
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => handleOpenConfig(p)}
                        className="btn-primary py-1.5 px-3 text-xs"
                      >
                        <Key className="w-3.5 h-3.5" />
                        <span>Connect</span>
                      </button>
                    )}
                  </div>
                </div>

                {isSelected && hasAccess && !isPublicAts && (
                  <div className="mt-3 pt-3 border-t border-white/10 space-y-3">
                    <div className="flex items-center gap-2 border-b border-white/10 pb-2">
                      <button
                        type="button"
                        onClick={() => setAuthMode('extension')}
                        className={`px-3 py-1 text-xs rounded-lg font-medium flex items-center gap-1.5 cursor-pointer ${
                          authMode === 'extension'
                            ? 'bg-primary-container/20 text-primary border border-primary/40'
                            : 'text-on-surface-variant hover:text-on-surface'
                        }`}
                      >
                        <Puzzle className="w-3.5 h-3.5" />
                        <span>Chrome Companion</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setAuthMode('cookie')}
                        className={`px-3 py-1 text-xs rounded-lg font-medium flex items-center gap-1.5 cursor-pointer ${
                          authMode === 'cookie'
                            ? 'bg-primary-container/20 text-primary border border-primary/40'
                            : 'text-on-surface-variant hover:text-on-surface'
                        }`}
                      >
                        <Lock className="w-3.5 h-3.5" />
                        <span>Manual Cookie</span>
                      </button>
                    </div>

                    {authMode === 'extension' ? (
                      <div className="space-y-2.5 p-1 text-xs text-on-surface-variant">
                        <ol className="space-y-1.5 list-decimal list-inside">
                          <li>Paste your <strong>Extension Pairing Token</strong> above into <strong>HuntFlow Companion</strong>.</li>
                          <li>Sign into <strong>{p.name}</strong> in Chrome (Google OAuth / 2FA supported).</li>
                          <li>Click <strong>Sync</strong> next to {p.name} inside the Chrome extension.</li>
                        </ol>
                        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                          <div className="flex items-center gap-2">
                            {p.login_url && (
                              <a
                                href={p.login_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="btn-secondary py-1.5 px-3 text-xs"
                              >
                                <ExternalLink className="w-3.5 h-3.5" />
                                <span>Open {p.name}</span>
                              </a>
                            )}
                            <button type="button" onClick={handleCopyApiUrl} className="btn-secondary py-1.5 px-3 text-xs">
                              {copiedUrl ? <Check className="w-3.5 h-3.5 text-secondary" /> : <Copy className="w-3.5 h-3.5" />}
                              <span>{copiedUrl ? 'Copied URL' : 'Copy API URL'}</span>
                            </button>
                          </div>
                          <button type="button" onClick={() => setSelectedKey(null)} className="btn-secondary py-1.5 px-3 text-xs">
                            Close
                          </button>
                        </div>
                      </div>
                    ) : (
                      <div className="space-y-2.5 p-1">
                        <input
                          type="password"
                          value={cookieVal}
                          onChange={(e) => setCookieVal(e.target.value)}
                          placeholder={`Paste session cookie for ${p.name}...`}
                          className="w-full input-luxury font-mono text-xs"
                        />
                        <div className="flex justify-end gap-2">
                          <button type="button" onClick={() => setSelectedKey(null)} className="btn-secondary py-1.5 px-3 text-xs">
                            Cancel
                          </button>
                          <button
                            type="button"
                            onClick={() => void handleManualSave(p.platform_key)}
                            disabled={isSaving || !cookieVal}
                            className="btn-primary py-1.5 px-3.5 text-xs"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>{isSaving ? 'Saving...' : 'Save Session'}</span>
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>

        {/* Recent Master -> Portal Sync Logs */}
        {syncLogs.length > 0 && (
          <div className="p-3 rounded-xl bg-surface-container-low border border-white/10 space-y-1.5 max-h-28 overflow-y-auto terminal-scroll">
            <div className="text-[11px] font-semibold text-primary flex items-center gap-1.5">
              <CloudLightning className="w-3.5 h-3.5" />
              <span>Recent Master-to-Portal Sync Results</span>
            </div>
            {syncLogs.slice(0, 4).map((log) => (
              <div key={log.id} className="text-[11px] text-on-surface-variant flex items-start justify-between gap-2">
                <span className="truncate">
                  <strong className="text-on-surface">{log.portal_name}</strong> ({log.status}): {log.message}
                </span>
              </div>
            ))}
          </div>
        )}

        {/* Footer */}
        <div className="pt-3 border-t border-white/10 flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2">
            <button type="button" onClick={() => void onSync()} disabled={syncing} className="btn-secondary py-2 px-3 text-xs">
              <RefreshCw className={`w-3.5 h-3.5 text-primary ${syncing ? 'animate-spin' : ''}`} />
              <span>{syncing ? 'Verifying...' : 'Verify Sessions'}</span>
            </button>
            {onSyncPortalsToMaster && (
              <button
                type="button"
                onClick={() => void onSyncPortalsToMaster()}
                disabled={syncingPortals}
                className="btn-primary py-2 px-3.5 text-xs"
              >
                <UploadCloud className={`w-3.5 h-3.5 ${syncingPortals ? 'animate-pulse' : ''}`} />
                <span>{syncingPortals ? 'Syncing Profiles...' : 'Sync Master Profile to Portals'}</span>
              </button>
            )}
            {onRefresh && (
              <button
                type="button"
                onClick={() => void handleRefreshStatus()}
                disabled={refreshing}
                className="btn-secondary py-2 px-3 text-xs"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
                <span>Refresh</span>
              </button>
            )}
          </div>

          <button type="button" onClick={onClose} className="btn-secondary py-2 px-4 text-xs">
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
