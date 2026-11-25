'use client';

import React, { useState } from 'react';
import { X, Globe2, CheckCircle2, RefreshCw, Key, ShieldCheck, Laptop, Lock, ArrowRight, AlertCircle } from 'lucide-react';
import { PlatformConnection } from '../types';
import { API } from '../services/api';

interface PlatformModalProps {
  platforms: PlatformConnection[];
  onClose: () => void;
  onConnect: (data: { platform_key: string; session_cookie?: string; username?: string; password?: string; api_key?: string }) => Promise<void>;
  onDisconnect: (platform_key: string) => Promise<void>;
  onSync: () => Promise<void>;
  syncing: boolean;
}

export const PlatformModal: React.FC<PlatformModalProps> = ({
  platforms,
  onClose,
  onConnect,
  onDisconnect,
  onSync,
  syncing
}) => {
  const [selectedKey, setSelectedKey] = useState<string | null>(null);
  const [authMode, setAuthMode] = useState<'browser' | 'cookie'>('browser');
  
  // Credentials
  const [usernameVal, setUsernameVal] = useState<string>('');
  const [passwordVal, setPasswordVal] = useState<string>('');
  const [cookieVal, setCookieVal] = useState<string>('');
  
  // Interactive Login State
  const [interactiveLoading, setInteractiveLoading] = useState<boolean>(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [statusType, setStatusType] = useState<'info' | 'success' | 'error' | '2fa'>('info');
  const [requiresOtp, setRequiresOtp] = useState<boolean>(false);
  const [otpVal, setOtpVal] = useState<string>('');
  const [challengeScreenshot, setChallengeScreenshot] = useState<string | null>(null);
  const [savingKey, setSavingKey] = useState<string | null>(null);

  const handleOpenConfig = (p: PlatformConnection) => {
    setSelectedKey(p.platform_key);
    // Greenhouse and Lever are naturally API-key based
    if (p.auth_type === 'api_key') {
      setAuthMode('cookie');
    } else {
      setAuthMode('browser');
    }
    setCookieVal('');
    setUsernameVal('');
    setPasswordVal('');
    setStatusMessage(null);
    setRequiresOtp(false);
    setOtpVal('');
    setChallengeScreenshot(null);
  };

  // 1. Interactive Browser-Assisted Login (Approach 1)
  const handleInteractiveLogin = async (platform_key: string) => {
    setInteractiveLoading(true);
    setStatusType('info');
    setStatusMessage('Launching stealth Playwright browser... Navigating to portal login...');
    setRequiresOtp(false);
    setChallengeScreenshot(null);

    try {
      const res = await API.startInteractiveLogin({
        platform_key,
        username: usernameVal,
        password: passwordVal
      });

      if (res.status === 'SUCCESS') {
        setStatusType('success');
        setStatusMessage(res.message || 'Successfully authenticated! Session persisted.');
        // Refresh platforms in background
        await onConnect({ platform_key, username: usernameVal });
        setTimeout(() => {
          setSelectedKey(null);
          setStatusMessage(null);
        }, 1500);
      } else if (res.status === '2FA_REQUIRED' || res.status === 'INPUT_REQUIRED') {
        setStatusType('2fa');
        setStatusMessage(res.message);
        setRequiresOtp(true);
        if (res.screenshot) setChallengeScreenshot(res.screenshot);
      } else {
        setStatusType('error');
        setStatusMessage(res.message || 'Authentication could not be completed. Check credentials.');
        if (res.screenshot) setChallengeScreenshot(res.screenshot);
      }
    } catch (err: unknown) {
      setStatusType('error');
      const msg = err instanceof Error ? err.message : 'Connection failed';
      setStatusMessage(`Error: ${msg}`);
    } finally {
      setInteractiveLoading(false);
    }
  };

  // 2. Submit 2FA / OTP Code
  const handleSubmitOtp = async (platform_key: string) => {
    if (!otpVal.trim()) return;
    setInteractiveLoading(true);
    setStatusType('info');
    setStatusMessage('Verifying code on portal...');

    try {
      const res = await API.submitLoginOtp({
        platform_key,
        otp_code: otpVal.trim()
      });

      if (res.status === 'SUCCESS') {
        setStatusType('success');
        setStatusMessage(res.message || '2FA verified! Long-term session state saved.');
        await onConnect({ platform_key, username: usernameVal });
        setTimeout(() => {
          setSelectedKey(null);
          setStatusMessage(null);
          setRequiresOtp(false);
          setChallengeScreenshot(null);
        }, 1500);
      } else {
        setStatusType('error');
        setStatusMessage(res.message || 'Invalid or expired code. Please try again.');
        if (res.screenshot) setChallengeScreenshot(res.screenshot);
      }
    } catch (err: unknown) {
      setStatusType('error');
      const msg = err instanceof Error ? err.message : 'OTP verification failed';
      setStatusMessage(`Error: ${msg}`);
    } finally {
      setInteractiveLoading(false);
    }
  };

  // 3. Fallback: Manual Cookie or API Key
  const handleManualSave = async (platform_key: string) => {
    setSavingKey(platform_key);
    try {
      await onConnect({
        platform_key,
        session_cookie: cookieVal,
        username: usernameVal,
        password: passwordVal,
        api_key: cookieVal
      });
      setSelectedKey(null);
    } finally {
      setSavingKey(null);
    }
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
              <h3 className="font-headline-sm text-on-surface">Connected Platforms & Portals</h3>
              <p className="font-body-sm text-on-surface-variant">
                Authenticate portals to enable automated 24/7 scraping, profile synchronization, and Playwright auto-apply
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

        {/* Content List */}
        <div className="overflow-y-auto terminal-scroll pr-2 space-y-3 flex-1">
          {platforms.map(p => {
            const isSelected = selectedKey === p.platform_key;
            const isSaving = savingKey === p.platform_key;

            return (
              <div
                key={p.platform_key}
                className={`p-4 rounded-2xl border transition-all ${
                  p.is_connected
                    ? 'bg-input-base border-primary-container/50 shadow-sm'
                    : 'bg-input-base/70 border-tertiary-accent/40'
                }`}
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-2.5 h-2.5 rounded-full ${
                        p.is_connected ? 'bg-primary shadow-sm shadow-primary-container/50' : 'bg-tertiary-accent'
                      }`}
                    />
                    <div>
                      <div className="font-semibold text-sm text-on-surface flex items-center gap-2">
                        {p.name}
                        {p.is_connected ? (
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
                        {p.is_connected && p.last_synced_at
                          ? `Last synced: ${new Date(p.last_synced_at).toLocaleDateString()} • Session active (Rolling refresh)`
                          : `Auth method: ${p.auth_type.replace('_', ' ').toUpperCase()}`}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2">
                    {p.is_connected ? (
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
                {isSelected && (
                  <div className="mt-3 pt-3 border-t border-tertiary-accent/40 space-y-3">
                    {/* Mode Tabs */}
                    <div className="flex items-center gap-2 border-b border-tertiary-accent/30 pb-2">
                      <button
                        type="button"
                        onClick={() => setAuthMode('browser')}
                        className={`px-3 py-1 text-xs rounded-lg font-medium transition-all flex items-center gap-1.5 ${
                          authMode === 'browser'
                            ? 'bg-primary-container/20 text-primary-container border border-primary-container/40'
                            : 'text-on-surface-variant hover:text-on-surface'
                        }`}
                      >
                        <Laptop className="w-3.5 h-3.5" />
                        <span>Browser Login (Recommended)</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => setAuthMode('cookie')}
                        className={`px-3 py-1 text-xs rounded-lg font-medium transition-all flex items-center gap-1.5 ${
                          authMode === 'cookie'
                            ? 'bg-primary-container/20 text-primary-container border border-primary-container/40'
                            : 'text-on-surface-variant hover:text-on-surface'
                        }`}
                      >
                        <Lock className="w-3.5 h-3.5" />
                        <span>Manual Cookie / API Key</span>
                      </button>
                    </div>

                    {authMode === 'browser' ? (
                      /* Tab 1: Interactive Browser Login */
                      <div className="space-y-3">
                        <p className="font-body-sm text-xs text-on-surface-variant">
                          Enter your credentials. Playwright will log in securely, handle any 2FA challenge, and capture the authenticated session state for long-term use.
                        </p>

                        <div className="grid grid-cols-2 gap-3">
                          <div>
                            <label className="font-label-sm text-on-surface">Email / Username</label>
                            <input
                              type="text"
                              value={usernameVal}
                              onChange={e => setUsernameVal(e.target.value)}
                              placeholder="user@example.com"
                              className="w-full input-luxury mt-1 text-xs"
                              disabled={interactiveLoading}
                            />
                          </div>
                          <div>
                            <label className="font-label-sm text-on-surface">Password</label>
                            <input
                              type="password"
                              value={passwordVal}
                              onChange={e => setPasswordVal(e.target.value)}
                              placeholder="••••••••••••"
                              className="w-full input-luxury mt-1 font-mono text-xs"
                              disabled={interactiveLoading}
                            />
                          </div>
                        </div>

                        {/* Status / 2FA Challenge Box */}
                        {statusMessage && (
                          <div
                            className={`p-3 rounded-xl border text-xs space-y-2 ${
                              statusType === 'success'
                                ? 'bg-primary/10 border-primary/40 text-primary'
                                : statusType === 'error'
                                ? 'bg-error/10 border-error/40 text-error'
                                : statusType === '2fa'
                                ? 'bg-amber-500/10 border-amber-500/40 text-amber-300'
                                : 'bg-surface border-tertiary-accent/50 text-on-surface-variant'
                            }`}
                          >
                            <div className="flex items-center gap-2">
                              {statusType === 'success' ? (
                                <CheckCircle2 className="w-4 h-4 shrink-0" />
                              ) : statusType === 'error' ? (
                                <AlertCircle className="w-4 h-4 shrink-0" />
                              ) : (
                                <ShieldCheck className="w-4 h-4 shrink-0 text-amber-400" />
                              )}
                              <span>{statusMessage}</span>
                            </div>

                            {/* Verification Screenshot Preview */}
                            {challengeScreenshot && (
                              <div className="mt-2 rounded-lg overflow-hidden border border-tertiary-accent/50 bg-black">
                                <img
                                  src={challengeScreenshot}
                                  alt="Portal Verification Screen"
                                  className="w-full max-h-48 object-contain"
                                />
                              </div>
                            )}

                            {/* OTP Code Input */}
                            {requiresOtp && (
                              <div className="pt-2 flex items-center gap-2">
                                <input
                                  type="text"
                                  value={otpVal}
                                  onChange={e => setOtpVal(e.target.value)}
                                  placeholder="Enter 6-digit OTP / Code"
                                  className="input-luxury text-xs font-mono py-1.5 px-3 flex-1"
                                  disabled={interactiveLoading}
                                  autoFocus
                                />
                                <button
                                  type="button"
                                  onClick={() => handleSubmitOtp(p.platform_key)}
                                  disabled={interactiveLoading || !otpVal.trim()}
                                  className="btn-primary py-1.5 px-4 text-xs"
                                >
                                  <span>{interactiveLoading ? 'Verifying...' : 'Submit Code'}</span>
                                  <ArrowRight className="w-3.5 h-3.5" />
                                </button>
                              </div>
                            )}
                          </div>
                        )}

                        {!requiresOtp && (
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
                              onClick={() => handleInteractiveLogin(p.platform_key)}
                              disabled={interactiveLoading || !usernameVal || !passwordVal}
                              className="btn-primary py-1.5 px-4 text-xs"
                            >
                              <Laptop className="w-3.5 h-3.5" />
                              <span>{interactiveLoading ? 'Connecting...' : 'Launch & Authenticate'}</span>
                            </button>
                          </div>
                        )}
                      </div>
                    ) : (
                      /* Tab 2: Manual Cookie / API Key */
                      <div className="space-y-3">
                        <p className="font-body-sm text-xs text-on-surface-variant">
                          Enter your session token or API key. Cookies are formatted into Playwright storage state automatically.
                        </p>

                        <div>
                          <label className="font-label-sm text-on-surface">
                            {p.auth_type === 'api_key' ? 'API Key / Secret' : 'Session Cookie (e.g. li_at, APPSESSID)'}
                          </label>
                          <input
                            type="password"
                            value={cookieVal}
                            onChange={e => setCookieVal(e.target.value)}
                            placeholder={p.auth_type === 'api_key' ? 'Paste API Key...' : `Paste ${p.name === 'LinkedIn' ? 'li_at' : 'session'} cookie value...`}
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
          <button
            onClick={onSync}
            disabled={syncing}
            className="btn-secondary py-2 px-4 text-xs"
          >
            <RefreshCw className={`w-3.5 h-3.5 text-primary-container ${syncing ? 'animate-spin' : ''}`} />
            <span>{syncing ? 'Synchronizing Portals...' : 'Sync All Portals'}</span>
          </button>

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
