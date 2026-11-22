'use client';

import React, { useState } from 'react';
import { X, CloudLightning, Play, CheckCircle2 } from 'lucide-react';
import { DaemonStatus } from '../types';

interface DaemonSettingsModalProps {
  status: DaemonStatus | null;
  onClose: () => void;
  onToggle: (enable: boolean) => void;
  onTriggerNow: () => void;
}

export const DaemonSettingsModal: React.FC<DaemonSettingsModalProps> = ({
  status,
  onClose,
  onToggle,
  onTriggerNow
}) => {
  const [triggering, setTriggering] = useState(false);
  const [triggeredMsg, setTriggeredMsg] = useState(false);

  const handleTrigger = async () => {
    setTriggering(true);
    await onTriggerNow();
    setTriggering(false);
    setTriggeredMsg(true);
    setTimeout(() => setTriggeredMsg(false), 4000);
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 modal-curtain">
      <div className="w-full max-w-lg modal-surface p-7 space-y-6">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-tertiary-accent/40 pb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-input-base border border-tertiary-accent/60 text-primary-container">
              <CloudLightning className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-headline-sm text-on-surface">24/7 Cloud Autonomous Hunter</h3>
              <p className="font-body-sm text-on-surface-variant">Zero-touch scheduled scraping, ranking & auto-apply</p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-2 rounded-full text-outline hover:text-on-surface hover:bg-surface-bright transition-all cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Status Switch */}
        <div className="bg-input-base border border-tertiary-accent/50 p-4 rounded-2xl flex items-center justify-between">
          <div>
            <div className="font-semibold font-body-sm text-on-surface">Cloud Autonomous Mode</div>
            <div className="font-body-sm text-on-surface-variant/80 mt-0.5 text-xs">
              {status?.is_running ? 'Agent runs headlessly on scheduled intervals in background.' : 'Daemon currently paused.'}
            </div>
          </div>
          <button
            onClick={() => onToggle(!status?.is_running)}
            className={status?.is_running ? 'btn-primary py-2 px-4 text-xs' : 'btn-secondary py-2 px-4 text-xs'}
          >
            {status?.is_running ? 'Active (ON)' : 'Enable (OFF)'}
          </button>
        </div>

        {/* Schedule & Parameters */}
        <div className="space-y-3 font-label-sm">
          <div className="flex justify-between py-2 border-b border-tertiary-accent/25">
            <span className="text-outline">Execution Cadence</span>
            <span className="font-mono text-on-surface">Every {status?.interval_hours || 6} hours</span>
          </div>

          <div className="flex justify-between py-2 border-b border-tertiary-accent/25">
            <span className="text-outline">Minimum Fit Threshold (pgvector)</span>
            <span className="font-mono text-primary font-bold">&gt;= {status?.min_match_score || 80}%</span>
          </div>

          <div className="flex justify-between py-2 border-b border-tertiary-accent/25">
            <span className="text-outline">Max Applications / Cycle</span>
            <span className="font-mono text-on-surface">{status?.max_apply_per_cycle || 5} submissions</span>
          </div>

          <div className="flex justify-between py-2 border-b border-tertiary-accent/25">
            <span className="text-outline">Webhook Summary Alerts</span>
            <span className="font-mono text-primary-container">
              {status?.webhook_configured ? 'Connected (Discord / Slack)' : 'Not set (Optional)'}
            </span>
          </div>

          <div className="flex justify-between py-2 border-b border-tertiary-accent/25">
            <span className="text-outline">Next Scheduled Run</span>
            <span className="font-mono text-on-surface-variant">
              {status?.next_run_time ? new Date(status.next_run_time).toLocaleString() : 'Pending trigger'}
            </span>
          </div>
        </div>

        {/* Trigger Now Action */}
        <div className="pt-2 border-t border-tertiary-accent/30 flex items-center justify-between">
          <button
            onClick={handleTrigger}
            disabled={triggering}
            className="btn-secondary py-2 px-4 text-xs"
          >
            <Play className={`w-3.5 h-3.5 text-primary ${triggering ? 'animate-spin' : ''}`} />
            <span>{triggering ? 'Dispatching...' : 'Trigger Immediate Cycle'}</span>
          </button>

          {triggeredMsg && (
            <span className="flex items-center gap-1.5 text-xs text-primary font-mono">
              <CheckCircle2 className="w-3.5 h-3.5" />
              <span>Cycle Queued</span>
            </span>
          )}

          <button
            onClick={onClose}
            className="btn-primary py-2 px-5 text-xs"
          >
            Done
          </button>
        </div>
      </div>
    </div>
  );
};
