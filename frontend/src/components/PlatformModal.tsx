'use client';

import React, { useState } from 'react';
import { X, Globe2, CheckCircle2, RefreshCw, Key } from 'lucide-react';
import { PlatformConnection } from '../types';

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
  const [cookieVal, setCookieVal] = useState<string>('');
  const [usernameVal, setUsernameVal] = useState<string>('');
  const [passwordVal, setPasswordVal] = useState<string>('');
  const [savingKey, setSavingKey] = useState<string | null>(null);

  const handleOpenConfig = (p: PlatformConnection) => {
    setSelectedKey(p.platform_key);
    setCookieVal('');
    setUsernameVal('');
    setPasswordVal('');
  };

  const handleSave = async (platform_key: string) => {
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
      <div className="modal-surface p-7 max-w-2xl w-full max-h-[85vh] flex flex-col justify-between space-y-5">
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
                          ? `Last synced: ${new Date(p.last_synced_at).toLocaleDateString()} • Session active`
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
                    <p className="font-body-sm text-xs text-on-surface-variant">
                      Enter your {p.name} session token or credentials. Sensitive credentials are encrypted locally inside the volume.
                    </p>

                    {p.auth_type === 'session_cookie' || p.auth_type === 'api_key' ? (
                      <div>
                        <label className="font-label-sm text-on-surface">Session Cookie / Token</label>
                        <input
                          type="password"
                          value={cookieVal}
                          onChange={e => setCookieVal(e.target.value)}
                          placeholder={`Paste ${p.name === 'LinkedIn' ? 'li_at' : 'session'} cookie value here...`}
                          className="w-full input-luxury mt-1 font-mono text-xs"
                        />
                      </div>
                    ) : (
                      <div className="grid grid-cols-2 gap-3">
                        <div>
                          <label className="font-label-sm text-on-surface">Username / Email</label>
                          <input
                            type="text"
                            value={usernameVal}
                            onChange={e => setUsernameVal(e.target.value)}
                            placeholder="user@example.com"
                            className="w-full input-luxury mt-1 text-xs"
                          />
                        </div>
                        <div>
                          <label className="font-label-sm text-on-surface">Password / App Key</label>
                          <input
                            type="password"
                            value={passwordVal}
                            onChange={e => setPasswordVal(e.target.value)}
                            placeholder="••••••••••••"
                            className="w-full input-luxury mt-1 font-mono text-xs"
                          />
                        </div>
                      </div>
                    )}

                    <div className="flex justify-end gap-2 pt-2">
                      <button
                        onClick={() => setSelectedKey(null)}
                        className="btn-secondary py-1.5 px-4 text-xs"
                      >
                        Cancel
                      </button>
                      <button
                        onClick={() => handleSave(p.platform_key)}
                        disabled={isSaving}
                        className="btn-primary py-1.5 px-4 text-xs"
                      >
                        <CheckCircle2 className="w-3.5 h-3.5" />
                        <span>{isSaving ? 'Connecting...' : 'Save & Authenticate'}</span>
                      </button>
                    </div>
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
