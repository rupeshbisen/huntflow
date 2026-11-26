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
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#090a0f]/85 backdrop-blur-xl">
      <div className="max-w-[1360px] mx-auto px-4 sm:px-6 lg:px-10 min-h-16 py-2.5 flex flex-wrap lg:flex-nowrap items-center justify-between gap-3">
        {/* Brand */}
        <Logo size="sm" />

        {/* Navigation Tabs - Compact Segmented Focus Switcher */}
        <nav
          aria-label="Primary sections"
          className="flex items-center gap-1 bg-surface-container-low p-1 rounded-xl border border-white/10"
        >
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
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`px-3.5 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-all cursor-pointer ${
                  isActive
                    ? "bg-primary-container/20 text-primary border border-primary/40 shadow-sm"
                    : "text-on-surface-variant border border-transparent hover:text-on-surface hover:bg-white/5"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </nav>

        {/* Right Status & Actions - Fits Cleanly on One Row */}
        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={onOpenPlatformModal}
            className="btn-secondary py-1.5 px-3 text-xs whitespace-nowrap"
            title="Manage Portal Credentials & Cookies"
          >
            <Globe2 className="w-3.5 h-3.5 text-primary" />
            <span>Portals ({connectedCount}/10)</span>
          </button>

          <button
            type="button"
            onClick={onOpenDaemonSettings}
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium border whitespace-nowrap transition-all cursor-pointer ${
              daemonStatus?.is_running
                ? "bg-secondary/10 border-secondary/35 text-secondary"
                : "bg-white/4 border-white/10 text-outline hover:text-on-surface"
            }`}
            title="Configure 24/7 Cloud Background Hunter"
          >
            <CloudLightning
              className={`w-3.5 h-3.5 ${daemonStatus?.is_running ? "text-secondary animate-pulse" : "text-outline"}`}
            />
            <span>24/7 {daemonStatus?.is_running ? "ON" : "OFF"}</span>
          </button>

          <div
            className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-[11px] font-mono bg-white/4 border border-white/10 text-on-surface-variant whitespace-nowrap"
            title="Active AI Provider"
          >
            <Cpu className="w-3.5 h-3.5 text-primary" />
            <span>{llmConfig?.provider?.toUpperCase() || "AUTO"}</span>
          </div>

          <button
            type="button"
            onClick={onTriggerHunt}
            disabled={isHunting}
            className="btn-primary py-1.5 px-3.5 text-xs whitespace-nowrap"
            title="Trigger Instant Autonomous Scrape & Apply Cycle"
          >
            <Sparkles className={`w-3.5 h-3.5 ${isHunting ? "animate-spin" : ""}`} />
            <span>{isHunting ? "Hunting..." : "Run Hunt"}</span>
          </button>
        </div>
      </div>
    </header>
  );
};
