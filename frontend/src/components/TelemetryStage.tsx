"use client";

import React, { useEffect, useState, useRef } from "react";
import { Terminal, Play } from "lucide-react";
import { TelemetryLog } from "../types";

interface TelemetryStageProps {
  onStartRun: () => void;
  isRunning: boolean;
}

export const TelemetryStage: React.FC<TelemetryStageProps> = ({
  onStartRun,
  isRunning,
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
    const eventSource = new EventSource("/api/v1/apply/stream");

    eventSource.addEventListener("log", (event: MessageEvent<string>) => {
      try {
        const data = JSON.parse(event.data);
        setLogs((prev) => [...prev.slice(-150), data]);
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
      <div className="bg-surface-container-lowest border border-tertiary-accent/50 rounded-[2rem] p-6 shadow-2xl h-135 flex flex-col justify-between">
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
    </div>
  );
};
