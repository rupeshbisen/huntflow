"use client";

import React from "react";
import { CloudLightning, Cpu, Globe2, Sparkles } from "lucide-react";
import { DaemonStatus, LLMConfig } from "../types";
import { Logo } from "./Logo";

interface NavbarProps {
  activeTab: "jobs" | "profile" | "telemetry" | "analytics";
  setActiveTab: (tab: "jobs" | "profile" | "telemetry" | "analytics") => void;
  daemonStatus: DaemonStatus | null;
  llmConfig: LLMConfig | null;
  onOpenDaemonSettings: () => void;
  onOpenPlatformModal: () => void;
  connectedCount: number;
  onTriggerHunt: () => void;
  isHunting: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  setActiveTab,
  daemonStatus,
  llmConfig,
  onOpenDaemonSettings,
  onOpenPlatformModal,
  connectedCount,
  onTriggerHunt,
  isHunting,
}) => {
  return (
    <header className="sticky top-0 z-40 px-6 py-3.5 bg-surface/95 backdrop-blur-md border-b border-outline-variant/40 shadow-sm">
      <div className="max-w-7xl mx-auto flex flex-wrap items-center justify-between gap-4">
        {/* Brand */}
        <Logo size="md" />

        {/* Navigation Tabs - Full Pill Geometry from design.md */}
        <nav className="flex items-center gap-1.5 bg-surface-container-low p-1.5 rounded-full border border-outline-variant/60 shadow-inner">
          {([
            { id: "jobs", label: "Job Feed" },
            { id: "telemetry", label: "Live Telemetry" },
            { id: "profile", label: "Master Profile" },
            { id: "analytics", label: "Pipeline CRM" },
          ] as const).map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`px-4 py-2 rounded-full font-label-md transition-all duration-200 cursor-pointer ${
                  isActive
                    ? "bg-primary-container text-neutral-dark font-semibold shadow-md shadow-primary-container/20"
                    : "text-on-surface-variant hover:text-on-surface hover:bg-surface-container-high"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>

        {/* Right Status Actions */}
        <div className="flex items-center gap-2.5">
          {/* Trigger Hunt Action Button - Primary Pill Action */}
          <button
            onClick={onTriggerHunt}
            disabled={isHunting}
            className="btn-primary"
            title="Trigger Instant Autonomous Scrape & Apply Cycle"
          >
            <Sparkles className={`w-3.5 h-3.5 ${isHunting ? "animate-spin" : ""}`} />
            <span>{isHunting ? "Hunting..." : "Trigger Automation"}</span>
          </button>

          {/* Connect Platforms Modal Button - Secondary Pill Action */}
          <button
            onClick={onOpenPlatformModal}
            className="btn-secondary"
            title="Manage Portal Credentials & Cookies"
          >
            <Globe2 className="w-3.5 h-3.5 text-primary" />
            <span>Portals ({connectedCount}/10)</span>
          </button>

          {/* Cloud Daemon Badge */}
          <button
            onClick={onOpenDaemonSettings}
            className={`flex items-center gap-2 px-3.5 py-2 rounded-full font-label-sm border transition-all cursor-pointer ${
              daemonStatus?.is_running
                ? "bg-surface-container border-primary-container/60 text-primary shadow-sm shadow-primary-container/10"
                : "bg-surface-container-low border-outline-variant text-outline hover:border-outline"
            }`}
            title="Configure 24/7 Cloud Background Hunter"
          >
            <CloudLightning
              className={`w-3.5 h-3.5 ${daemonStatus?.is_running ? "text-primary animate-pulse" : "text-outline"}`}
            />
            <span>24/7: {daemonStatus?.is_running ? "ON" : "OFF"}</span>
          </button>

          {/* Active LLM Provider Pill */}
          <div className="flex items-center gap-1.5 px-3.5 py-2 rounded-full font-label-sm bg-surface-container-low border border-outline-variant text-on-surface-variant">
            <Cpu className="w-3.5 h-3.5 text-primary" />
            <span>{llmConfig?.provider?.toUpperCase() || "AUTO"}</span>
          </div>
        </div>
      </div>
    </header>
  );
};
