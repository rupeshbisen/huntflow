"use client";

import React from "react";
import {
  CloudLightning,
  Cpu,
  Globe2,
  LogOut,
  Shield,
  Sparkles,
} from "lucide-react";
import { AuthUser, DaemonStatus, LLMConfig } from "../types";
import { Logo } from "./Logo";

export type AppTab = "jobs" | "applications" | "profile" | "telemetry" | "analytics" | "admin";

interface NavbarProps {
  activeTab: AppTab;
  setActiveTab: (tab: AppTab) => void;
  daemonStatus: DaemonStatus | null;
  llmConfig: LLMConfig | null;
  user?: AuthUser | null;
  onLogout?: () => void;
  onOpenDaemonSettings: () => void;
  onOpenPlatformModal: () => void;
  connectedCount: number;
  totalPortalsCount?: number;
  applicationsCount?: number;
  onTriggerHunt: () => void;
  isHunting: boolean;
}

export const Navbar: React.FC<NavbarProps> = ({
  activeTab,
  setActiveTab,
  daemonStatus,
  llmConfig,
  user,
  onLogout,
  onOpenDaemonSettings,
  onOpenPlatformModal,
  connectedCount,
  totalPortalsCount = 12,
  applicationsCount = 0,
  onTriggerHunt,
  isHunting,
}) => {
  const isAdmin = user?.role === "admin";
  const tabs: Array<{
    id: AppTab;
    label: string;
    badge?: number;
  }> = [
    { id: "jobs", label: "Job Feed" },
    { id: "applications", label: "Applications", badge: applicationsCount > 0 ? applicationsCount : undefined },
    { id: "telemetry", label: "Live Telemetry" },
    { id: "profile", label: "Master Profile" },
    { id: "analytics", label: "Pipeline CRM" },
    ...(isAdmin ? [{ id: "admin" as const, label: "Admin" }] : []),
  ];

  const daemonActive = Boolean(
    daemonStatus?.user_daemon_enabled ?? daemonStatus?.is_running,
  );

  return (
    <header className="sticky top-0 z-40 border-b border-white/10 bg-[#090a0f]/85 backdrop-blur-xl">
      <div className="max-w-340 mx-auto px-4 sm:px-6 lg:px-10 min-h-16 py-2.5 flex flex-wrap lg:flex-nowrap items-center justify-between gap-3">
        <Logo size="sm" />

        <nav
          aria-label="Primary sections"
          className="flex items-center gap-1 bg-surface-container-low p-1 rounded-xl border border-white/10"
        >
          {tabs.map((tab) => {
            const isActive = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                type="button"
                onClick={() => setActiveTab(tab.id)}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-all cursor-pointer inline-flex items-center gap-1.5 ${
                  isActive
                    ? "bg-primary-container/20 text-primary border border-primary/40 shadow-sm"
                    : "text-on-surface-variant border border-transparent hover:text-on-surface hover:bg-white/5"
                }`}
              >
                {tab.id === "admin" && <Shield className="w-3 h-3" />}
                <span>{tab.label}</span>
                {tab.badge !== undefined && (
                  <span className="px-1.5 py-0 rounded-full text-[10px] font-mono bg-primary/20 text-primary">
                    {tab.badge}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="flex items-center gap-2 shrink-0">
          {user?.plan && (
            <span
              className="hidden xl:inline-flex items-center px-2.5 py-1 rounded-lg text-[10px] font-mono font-semibold bg-primary-container/15 text-primary border border-primary/30 uppercase"
              title={`Current Plan: ${user.plan.name}`}
            >
              {user.plan.plan_key}
            </span>
          )}

          <button
            type="button"
            onClick={onOpenPlatformModal}
            className="btn-secondary py-1.5 px-2.5 text-xs whitespace-nowrap"
            title="Manage Dynamic Portals, Chrome Extension Token & Profile Sync"
          >
            <Globe2 className="w-3.5 h-3.5 text-primary" />
            <span>
              Portals ({connectedCount}/{totalPortalsCount})
            </span>
          </button>

          <button
            type="button"
            onClick={onOpenDaemonSettings}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-xs font-medium border whitespace-nowrap transition-all cursor-pointer ${
              daemonActive
                ? "bg-secondary/10 border-secondary/35 text-secondary"
                : "bg-white/4 border-white/10 text-outline hover:text-on-surface"
            }`}
            title="Configure 24/7 Cloud Background Hunter"
          >
            <CloudLightning
              className={`w-3.5 h-3.5 ${daemonActive ? "text-secondary animate-pulse" : "text-outline"}`}
            />
            <span>24/7 {daemonActive ? "ON" : "OFF"}</span>
          </button>

          <div
            className="hidden xl:inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-[11px] font-mono bg-white/4 border border-white/10 text-on-surface-variant whitespace-nowrap"
            title="Active AI Provider"
          >
            <Cpu className="w-3.5 h-3.5 text-primary" />
            <span>{llmConfig?.provider?.toUpperCase() || "AUTO"}</span>
          </div>

          <button
            type="button"
            onClick={onTriggerHunt}
            disabled={isHunting}
            className="btn-primary py-1.5 px-3 text-xs whitespace-nowrap"
            title="Trigger Instant Autonomous Scrape & Apply Cycle"
          >
            <Sparkles
              className={`w-3.5 h-3.5 ${isHunting ? "animate-spin" : ""}`}
            />
            <span>{isHunting ? "Hunting..." : "Run Hunt"}</span>
          </button>

          {onLogout && (
            <button
              type="button"
              onClick={onLogout}
              className="btn-secondary py-1.5 px-2.5 text-xs"
              title={`Sign out (${user?.email || ""})`}
              aria-label="Sign out"
            >
              <LogOut className="w-3.5 h-3.5 text-outline" />
            </button>
          )}
        </div>
      </div>
    </header>
  );
};
