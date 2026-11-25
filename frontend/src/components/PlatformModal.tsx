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
  Check
} from 'lucide-react';
import { PlatformConnection } from '../types';

interface PlatformModalProps {
  platforms: PlatformConnection[];
  onClose: () => void;
  onConnect: (data: { platform_key: string; session_cookie?: string; username?: string; password?: string; api_key?: string }) => Promise<void>;
  onDisconnect: (platform_key: string) => Promise<void>;
  onSync: () => Promise<void>;
  onRefresh?: () => Promise<void>;
  syncing: boolean;
}

const PORTAL_LOGIN_URLS: Record<string, string> = {
  linkedin: 'https://www.linkedin.com/login',
  naukri: 'https://www.naukri.com/nlogin/login',
  indeed: 'https://secure.indeed.com/auth',
  glassdoor: 'https://www.glassdoor.com/profile/login_input.htm',
  upwork: 'https://www.upwork.com/ab/account-security/login',
  jobright: 'https://jobright.ai/',
  monster: 'https://www.monster.com/',
  workindia: 'https://www.workindia.in/',
};

export const PlatformModal: React.FC<PlatformModalProps> = ({
  platforms,
  onClose,
  onConnect,
  onDisconnect,
  onSync,
  onRefresh,
  syncing
}) => {
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [authMode, setAuthMode] = useState<'extension' | 'cookie'>('extension');
  const [cookieVal, setCookieVal] = useState<string>('');
  const [savingKey, setSavingKey] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [copiedUrl, setCopiedUrl] = useState<boolean>(false);

  const handleOpenConfig = (p: PlatformConnection) => {
    setSelectedKey(p.platform_key);
    setAuthMode(p.auth_type === 'api_key' ? 'cookie' : 'extension');
    setCookieVal('');
  };

  const handleManualSave = async (platform_key: string) => {
    setSavingKey(platform_key);
    try {
      await onConnect({
        platform_key,
        session_cookie: cookieVal,
        api_key: cookieVal
      });
      setSelectedKey(null);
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

  const handleCopyApiUrl = () => {
    const apiUrl = `${window.location.protocol}//${window.location.hostname}:8000`;
    navigator.clipboard?.writeText(apiUrl);
    setCopiedUrl(true);
    setTimeout(() => setCopiedUrl(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 modal-curtain">
      <div className="modal-surface p-7 max-w-2xl w-full max-h-[88vh] flex flex-col justify-between space-y-5">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-tertiary-accent/40 pb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-input-base border border-tertiary-accent/60 text-primary-container">
              <Globe2 className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-headline-sm text-on-surface">Connected Platforms &amp; Portals</h3>
              <p className="font-body-sm text-on-surface-variant">
                Zero-login ATS boards run 24/7 automatically; connect personal portals natively via Chrome Companion
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-full text-outline hover:text-on-surface hover:bg-surface-bright transition-all cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Strategy Banner */}
        <div className="p-3.5 rounded-2xl bg-input-base border border-primary-container/30 flex items-start gap-3 text-xs">
          <CloudLightning className="w-4 h-4 text-primary-container shrink-0 mt-0.5" />
          <div className="text-on-surface-variant leading-relaxed">
            <strong className="text-on-surface">Hybrid 24/7 Cloud + Native OAuth:</strong> Public ATS portals (<strong>Greenhouse, Lever</strong>) work 24/7 with zero login. For portals using Google/Apple OAuth or 2FA (<strong>LinkedIn, Naukri, Indeed</strong>), sign in normally in Chrome and sync in 1 click using the <code className="px-1.5 py-0.5 rounded bg-surface text-primary-container font-mono">companion-extension/</code> folder.
          </div>
        </div>

        {/* Content List */}
        <div className="overflow-y-auto terminal-scroll pr-2 space-y-3 flex-1">
          {platforms.map(p => {
            const isPublicAts = p.auth_type === 'public_ats';
            const isSelected = selectedKey === p.platform_key;
            const isSaving = savingKey === p.platform_key;
            const loginUrl = PORTAL_LOGIN_URLS[p.platform_key];

            return (
              <div
                key={p.platform_key}
                className={`p-4 rounded-2xl border transition-all ${
                  p.is_connected || isPublicAts
                    ? 'bg-input-base border-primary-container/50 shadow-sm'
                    : 'bg-input-base/70 border-tertiary-accent/40'
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-2.5 h-2.5 rounded-full ${
                        p.is_connected || isPublicAts
                          ? 'bg-primary shadow-sm shadow-primary-container/50'
                          : 'bg-tertiary-accent'
                      }`}
                    />
                    <div>
                      <div className="font-semibold text-sm text-on-surface flex items-center gap-2">
                        {p.name}
                        {isPublicAts ? (
                          <span className="chip-luxury text-[9.5px] py-0.5 px-2 bg-surface-container-highest border-primary-container/40 text-primary">
                            24/7 Cloud Ready (No Login)
                          </span>
                        ) : p.is_connected ? (
                          <span className="chip-luxury text-[9.5px] py-0.5 px-2 bg-surface-container-highest border-primary-container/40 text-primary">
                            Connected
                          </span>
                        ) : (
                          <span className="chip-luxury text-[9.5px] py-0.5 px-2 bg-surface border-tertiary-accent/50 text-outline">
                            Disconnected
                          </span>
                        )}
                      </div>
                      <div className="font-label-sm text-outline mt-0.5 normal-case">
                        {isPublicAts
                          ? 'Public ATS API & direct career form • Zero cookies required'
                          : p.is_connected && p.last_synced_at
                          ? `Synced: ${new Date(p.last_synced_at).toLocaleDateString()} • Session stored (${p.profile_sync_status})`
                          : 'Supports Google/Apple OAuth & 2FA via Chrome Companion'}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {isPublicAts ? (
                      <span className="text-[11px] font-mono text-primary px-2.5 py-1 rounded-full bg-primary/10 border border-primary/30">
                        Auto-Active
                      </span>
                    ) : p.is_connected ? (
                      <button
                        onClick={() => onDisconnect(p.platform_key)}
                        className="px-3.5 py-1.5 rounded-full bg-secondary-container/80 border border-secondary-accent/50 hover:bg-tertiary-accent text-error font-label-sm transition-all cursor-pointer"
                      >
                        Disconnect
                      </button>
                    ) : (
                      <button
                        onClick={() => handleOpenConfig(p)}
                        className="btn-primary py-1.5 px-3.5 text-xs"
                      >
                        <Key className="w-3.5 h-3.5" />
                        <span>Connect</span>
                      </button>
                    )}
                  </div>
                </div>

                {/* Configuration form accordion */}
                {isSelected && !isPublicAts && (
                  <div className="mt-3 pt-3 border-t border-tertiary-accent/40 space-y-3">
                    {/* Mode Tabs */}
                    <div className="flex items-center gap-2 border-b border-tertiary-accent/30 pb-2">
                      <button
                        type="button"
                        onClick={() => setAuthMode('extension')}
                        className={`px-3 py-1 text-xs rounded-lg font-medium transition-all flex items-center gap-1.5 cursor-pointer ${
                          authMode === 'extension'
                            ? 'bg-primary-container/20 text-primary-container border border-primary-container/40'
                            : 'text-on-surface-variant hover:text-on-surface'
                        }`}
                      >
                        <Puzzle className="w-3.5 h-3.5" />
                        <span>Chrome Companion (OAuth &amp; 2FA Safe)</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setAuthMode('cookie')}
                        className={`px-3 py-1 text-xs rounded-lg font-medium transition-all flex items-center gap-1.5 cursor-pointer ${
                          authMode === 'cookie'
                            ? 'bg-primary-container/20 text-primary-container border border-primary-container/40'
                            : 'text-on-surface-variant hover:text-on-surface'
                        }`}
                      >
                        <Lock className="w-3.5 h-3.5" />
                        <span>Manual Cookie / Token</span>
                      </button>
                    </div>

                    {authMode === 'extension' ? (
                      /* Tab 1: Chrome Companion Extension Sync */
                      <div className="space-y-3 p-2">
                        <ol className="space-y-2 text-xs text-on-surface-variant list-decimal list-inside">
                          <li>
                            In Chrome, open <code className="px-1.5 py-0.5 rounded bg-surface text-on-surface font-mono">chrome://extensions</code>, enable <strong>Developer mode</strong>, and click <strong>Load unpacked</strong> &rarr; select <code className="px-1.5 py-0.5 rounded bg-surface text-primary-container font-mono">companion-extension/</code>.
                          </li>
                          <li>
                            Sign into <strong>{p.name}</strong> normally in your Chrome browser (Google, Apple, Microsoft OAuth &amp; 2FA all work natively).
                          </li>
                          <li>
                            Click the <strong>HuntFlow Companion</strong> icon in Chrome and click <strong>Sync</strong> next to {p.name}.
                          </li>
                        </ol>

                        <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                          <div className="flex items-center gap-2">
                            {loginUrl && (
                              <a
                                href={loginUrl}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="btn-secondary py-1.5 px-3 text-xs flex items-center gap-1.5"
                              >
                                <ExternalLink className="w-3.5 h-3.5" />
                                <span>Open {p.name} Login</span>
                              </a>
                            )}
                            <button
                              type="button"
                              onClick={handleCopyApiUrl}
                              className="btn-secondary py-1.5 px-3 text-xs flex items-center gap-1.5"
                            >
                              {copiedUrl ? <Check className="w-3.5 h-3.5 text-primary" /> : <Copy className="w-3.5 h-3.5" />}
                              <span>{copiedUrl ? 'Copied API URL' : 'Copy API URL'}</span>
                            </button>
                          </div>

                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => setSelectedKey(null)}
                              className="btn-secondary py-1.5 px-3 text-xs"
                            >
                              Close
                            </button>
                            {onRefresh && (
                              <button
                                type="button"
                                onClick={handleRefreshStatus}
                                disabled={refreshing}
                                className="btn-primary py-1.5 px-3.5 text-xs flex items-center gap-1.5"
                              >
                                <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
                                <span>{refreshing ? 'Checking...' : 'Verify Sync Status'}</span>
                              </button>
                            )}
                          </div>
                        </div>
                      </div>
                    ) : (
                      /* Tab 2: Manual Cookie / API Key */
                      <div className="space-y-3 p-2">
                        <p className="font-body-sm text-xs text-on-surface-variant">
                          Paste a session cookie directly as a manual fallback. HuntFlow formats it into Playwright storage state automatically.
                        </p>

                        <div>
                          <label className="font-label-sm text-on-surface">
                            Session Cookie (e.g. {p.name === 'LinkedIn' ? 'li_at' : 'APPSESSID / session'})
                          </label>
                          <input
                            type="password"
                            value={cookieVal}
                            onChange={e => setCookieVal(e.target.value)}
                            placeholder={`Paste ${p.name === 'LinkedIn' ? 'li_at' : 'session'} cookie value...`}
                            className="w-full input-luxury mt-1 font-mono text-xs"
                          />
                        </div>

                        <div className="flex justify-end gap-2 pt-2">
                          <button
                            type="button"
                            onClick={() => setSelectedKey(null)}
                            className="btn-secondary py-1.5 px-4 text-xs"
                          >
                            Cancel
                          </button>
                          <button
                            type="button"
                            onClick={() => handleManualSave(p.platform_key)}
                            disabled={isSaving || !cookieVal}
                            className="btn-primary py-1.5 px-4 text-xs"
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            <span>{isSaving ? 'Connecting...' : 'Save & Persist Session'}</span>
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

        {/* Footer */}
        <div className="pt-4 border-t border-tertiary-accent/40 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <button
              onClick={onSync}
              disabled={syncing}
              className="btn-secondary py-2 px-4 text-xs"
            >
              <RefreshCw className={`w-3.5 h-3.5 text-primary-container ${syncing ? 'animate-spin' : ''}`} />
              <span>{syncing ? 'Synchronizing...' : 'Sync All Portals'}</span>
            </button>
            {onRefresh && (
              <button
                onClick={handleRefreshStatus}
                disabled={refreshing}
                className="btn-secondary py-2 px-3.5 text-xs"
              >
                <RefreshCw className={`w-3.5 h-3.5 ${refreshing ? 'animate-spin' : ''}`} />
                <span>Refresh</span>
              </button>
            )}
          </div>

          <button
            onClick={onClose}
            className="btn-secondary py-2 px-5 text-xs"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
