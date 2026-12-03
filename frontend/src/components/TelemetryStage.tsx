"use client";

import React, { useEffect, useState, useRef } from "react";
import {
  Terminal,
  Play,
  ExternalLink,
  Sparkles,
  CheckCircle2,
  AlertCircle,
} from "lucide-react";
import { getAuthToken } from "../services/api";
import {
  TelemetryLog,
  DiscoveredJobSummary,
  ProcessedJobSummary,
  JobListing,
} from "../types";

interface TelemetryStageProps {
  onStartRun: () => void;
  isRunning: boolean;
  discoveredJobs?: DiscoveredJobSummary[];
  processedJobs?: ProcessedJobSummary[];
  queuedJobs?: JobListing[];
}

export const TelemetryStage: React.FC<TelemetryStageProps> = ({
  onStartRun,
  isRunning,
  discoveredJobs = [],
  processedJobs = [],
  queuedJobs = [],
}) => {
  const [logs, setLogs] = useState<TelemetryLog[]>([
    {
      timestamp: new Date().toLocaleTimeString(),
      level: "INFO",
      message:
        "Autonomous Telemetry Engine initialized. Listening to SSE event stream.",
    },
  ]);
  const logEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const token = getAuthToken();
    const streamUrl = token
      ? `/api/v1/apply/stream?token=${encodeURIComponent(token)}`
      : "/api/v1/apply/stream";
    const eventSource = new EventSource(streamUrl);

    eventSource.addEventListener("log", (event: MessageEvent<string>) => {
      try {
        const data = JSON.parse(event.data);
        setLogs((prev) => {
          const dup = prev.some(
            (item) =>
              item.message === data.message &&
              item.timestamp === data.timestamp &&
              item.level === data.level,
          );
          if (dup) return prev;
          return [...prev.slice(-150), data];
        });
      } catch (e) {
        console.error("SSE JSON error:", e);
      }
    });

    return () => {
      eventSource.close();
    };
  }, []);

  useEffect(() => {
    logEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const getLevelColor = (level: string) => {
    switch (level) {
      case "BOT_ACTION":
        return "text-primary bg-surface-container border-secondary-container";
      case "FORM_FILL":
        return "text-primary-container bg-surface-container border-outline-variant";
      case "SCREENING_QA":
        return "text-secondary bg-surface-container border-secondary-container";
      case "ATTACHMENT":
        return "text-on-surface bg-surface-container border-outline-variant";
      case "SUCCESS":
        return "text-on-surface bg-surface-container border-primary-container";
      case "WARN":
        return "text-primary bg-surface-container-high border-outline-variant";
      case "ERROR":
        return "text-error bg-surface-container-low border-error-container";
      default:
        return "text-outline bg-surface-container-low border-outline-variant/40";
    }
  };

  return (
    <div className="space-y-6">
      {/* Stage Header - Espresso Velvet Surface */}
      <div className="card-luxury p-7 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="p-3 rounded-2xl bg-input-base border border-tertiary-accent/60 text-primary-container">
            <Terminal className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-headline-sm text-on-surface flex items-center gap-3">
              <span>Playwright Live Telemetry Terminal</span>
              <span
                className={`w-2.5 h-2.5 rounded-full ${isRunning ? "bg-primary-container animate-ping" : "bg-tertiary-accent"}`}
              />
            </h2>
            <p className="font-body-sm text-on-surface-variant mt-1">
              Real-time DOM inspection, form injection, proposal submission, and
              AI reasoning traces
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button onClick={onStartRun} className="btn-primary">
            <Play className="w-3.5 h-3.5" />
            <span>Launch Batch Run</span>
          </button>
        </div>
      </div>

      {/* Terminal View - Roasted Void Substrate */}
      <div className="bg-surface-container-lowest border border-tertiary-accent/50 rounded-4xl p-6 shadow-2xl h-135 flex flex-col justify-between">
        <div className="overflow-y-auto terminal-scroll space-y-2.5 pr-2">
          {logs.map((log, index) => (
            <div
              key={index}
              className="flex items-start gap-3 py-1.5 border-b border-surface-container-low"
            >
              <span className="text-outline text-[11px] whitespace-nowrap pt-0.5 font-mono">
                {typeof log.timestamp === "number"
                  ? new Date(log.timestamp * 1000).toLocaleTimeString()
                  : log.timestamp}
              </span>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider border whitespace-nowrap font-mono ${getLevelColor(log.level)}`}
              >
                {log.level}
              </span>
              <span className="text-on-surface text-xs leading-relaxed break-all font-mono">
                {log.message}
              </span>
            </div>
          ))}
          <div ref={logEndRef} />
        </div>

        <div className="pt-3 border-t border-surface-container flex items-center justify-between text-[11px] text-outline font-mono">
          <span>
            Engine Status: {isRunning ? "Active Telemetry" : "Standby / Ready"}
          </span>
          <span>Buffer: {logs.length} events</span>
        </div>
      </div>

      {/* Concrete Jobs Found & Processed Breakdown */}
      <div className="card-luxury p-7 space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-tertiary-accent/40">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-input-base border border-tertiary-accent/60 text-primary">
              <Sparkles className="w-4 h-4" />
            </div>
            <div>
              <h3 className="font-headline-sm text-on-surface">
                Jobs Found &amp; Processed by Agent
              </h3>
              <p className="font-body-sm text-on-surface-variant mt-0.5">
                Specific job titles, companies, platforms, match scores, and
                per-job actions from autonomous hunting cycles
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs font-mono text-outline">
            <span className="chip-luxury">
              Discovered: {discoveredJobs.length}
            </span>
            <span className="chip-luxury">
              Processed: {processedJobs.length}
            </span>
          </div>
        </div>

        {/* Processed / Applied Jobs in Latest Cycle */}
        {processedJobs.length > 0 && (
          <div className="space-y-3">
            <h4 className="font-label-sm text-primary uppercase tracking-wider">
              Processed in Latest Autonomous Cycle ({processedJobs.length})
            </h4>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
              {processedJobs.map((job) => {
                const isSuccess =
                  job.status === "APPLIED" || job.status === "SUBMITTED";
                return (
                  <div
                    key={`${job.id}-${job.status}`}
                    className="bg-input-base border border-tertiary-accent/50 rounded-2xl p-4 flex flex-col justify-between gap-3"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2 mb-1.5">
                          <span className="chip-luxury">{job.platform}</span>
                          <span className="text-[11px] font-mono text-primary font-semibold">
                            {job.match_score}% match
                          </span>
                        </div>
                        <h5 className="font-semibold text-on-surface text-sm truncate">
                          {job.title}
                        </h5>
                        <p className="text-xs text-on-surface-variant truncate">
                          {job.company}
                        </p>
                      </div>

                      <span
                        className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-bold uppercase tracking-wider border shrink-0 ${
                          isSuccess
                            ? "bg-surface-container border-primary-container text-primary-container"
                            : "bg-surface-container-low border-outline-variant text-outline"
                        }`}
                      >
                        {isSuccess ? (
                          <CheckCircle2 className="w-3 h-3" />
                        ) : (
                          <AlertCircle className="w-3 h-3" />
                        )}
                        {job.status}
                      </span>
                    </div>

                    <div className="flex items-center justify-between gap-3 pt-2 border-t border-tertiary-accent/25">
                      <span className="text-xs text-on-surface-variant truncate">
                        {job.message}
                      </span>
                      {job.apply_url && (
                        <a
                          href={job.apply_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-xs text-primary hover:text-primary-container font-medium shrink-0"
                        >
                          <span>Posting</span>
                          <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {/* Newly Discovered Jobs in Latest Cycle */}
        {discoveredJobs.length > 0 && (
          <div className="space-y-3">
            <h4 className="font-label-sm text-primary-container uppercase tracking-wider">
              Newly Discovered Positions ({discoveredJobs.length})
            </h4>
            <div className="overflow-x-auto">
              <table className="w-full text-left font-body-sm">
                <thead>
                  <tr className="border-b border-tertiary-accent/40 text-outline font-label-sm">
                    <th className="py-2.5 px-3">Role &amp; Company</th>
                    <th className="py-2.5 px-3">Platform</th>
                    <th className="py-2.5 px-3">Location</th>
                    <th className="py-2.5 px-3">Match</th>
                    <th className="py-2.5 px-3">Status</th>
                    <th className="py-2.5 px-3 text-right">Posting</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-tertiary-accent/25">
                  {discoveredJobs.map((job) => (
                    <tr
                      key={job.id}
                      className="hover:bg-surface-bright/20 transition-colors"
                    >
                      <td className="py-2.5 px-3">
                        <div className="font-semibold text-on-surface">
                          {job.title}
                        </div>
                        <div className="text-xs text-on-surface-variant">
                          {job.company}
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <span className="chip-luxury">{job.platform}</span>
                      </td>
                      <td className="py-2.5 px-3 text-xs text-on-surface-variant">
                        {job.location} ({job.workplace_type})
                      </td>
                      <td className="py-2.5 px-3 font-mono text-primary font-semibold">
                        {job.match_score}%
                      </td>
                      <td className="py-2.5 px-3 text-xs font-mono text-outline">
                        {job.status}
                      </td>
                      <td className="py-2.5 px-3 text-right">
                        {job.apply_url ? (
                          <a
                            href={job.apply_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 text-xs text-primary hover:text-primary-container font-medium"
                          >
                            <span>Open</span>
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        ) : (
                          <span className="text-xs text-outline">—</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Fallback when daemon has not run a new cycle in this session */}
        {discoveredJobs.length === 0 && processedJobs.length === 0 && (
          <div className="space-y-3">
            {queuedJobs.length > 0 ? (
              <>
                <h4 className="font-label-sm text-outline uppercase tracking-wider">
                  No new cycle in this session yet — Top Matched Jobs Currently
                  in Agent Queue ({Math.min(8, queuedJobs.length)} of{" "}
                  {queuedJobs.length})
                </h4>
                <div className="overflow-x-auto">
                  <table className="w-full text-left font-body-sm">
                    <thead>
                      <tr className="border-b border-tertiary-accent/40 text-outline font-label-sm">
                        <th className="py-2.5 px-3">Role &amp; Company</th>
                        <th className="py-2.5 px-3">Platform</th>
                        <th className="py-2.5 px-3">Match</th>
                        <th className="py-2.5 px-3">Status</th>
                        <th className="py-2.5 px-3 text-right">Posting</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-tertiary-accent/25">
                      {queuedJobs.slice(0, 8).map((job) => (
                        <tr
                          key={job.id}
                          className="hover:bg-surface-bright/20 transition-colors"
                        >
                          <td className="py-2.5 px-3">
                            <div className="font-semibold text-on-surface">
                              {job.title}
                            </div>
                            <div className="text-xs text-on-surface-variant">
                              {job.company} · {job.location}
                            </div>
                          </td>
                          <td className="py-2.5 px-3">
                            <span className="chip-luxury">{job.platform}</span>
                          </td>
                          <td className="py-2.5 px-3 font-mono text-primary font-semibold">
                            {job.match_score}%
                          </td>
                          <td className="py-2.5 px-3 text-xs font-mono text-outline">
                            {job.status}
                          </td>
                          <td className="py-2.5 px-3 text-right">
                            {job.apply_url ? (
                              <a
                                href={job.apply_url}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 text-xs text-primary hover:text-primary-container font-medium"
                              >
                                <span>Open</span>
                                <ExternalLink className="w-3 h-3" />
                              </a>
                            ) : (
                              <span className="text-xs text-outline">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </>
            ) : (
              <p className="font-body-sm text-on-surface-variant">
                No cycle runs or queued positions yet. Click &ldquo;Launch Batch
                Run&rdquo; above or ingest jobs from the Job Feed to see every
                position the agent finds and processes.
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
};
