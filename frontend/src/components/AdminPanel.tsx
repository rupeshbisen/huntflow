"use client";

import React, { useCallback, useEffect, useState } from "react";
import {
  Shield,
  Plus,
  Flag,
  Globe2,
  Users,
  RefreshCw,
  Check,
  X,
} from "lucide-react";
import { API } from "../services/api";
import { AdminOverviewData } from "../types";

interface AdminPanelProps {
  onEntitlementsChanged?: () => Promise<void>;
}

export const AdminPanel: React.FC<AdminPanelProps> = ({
  onEntitlementsChanged,
}) => {
  const [data, setData] = useState<AdminOverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [newPortalKey, setNewPortalKey] = useState("");
  const [newPortalName, setNewPortalName] = useState("");
  const [newPortalDomains, setNewPortalDomains] = useState("");
  const [newPortalCookies, setNewPortalCookies] = useState("");
  const [newPortalLoginUrl, setNewPortalLoginUrl] = useState("");
  const [newPortalTier, setNewPortalTier] = useState(2);
  const [newFlagKey, setNewFlagKey] = useState("");
  const [newFlagDesc, setNewFlagDesc] = useState("");
  const [newFlagTier, setNewFlagTier] = useState(1);
  const [overrideFlagByUser, setOverrideFlagByUser] = useState<
    Record<string, string>
  >({});

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const overview = await API.getAdminOverview();
      setData(overview);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load admin overview.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let ignore = false;
    async function init() {
      try {
        const overview = await API.getAdminOverview();
        if (!ignore) setData(overview);
      } catch (err) {
        if (!ignore) {
          setError(
            err instanceof Error
              ? err.message
              : "Failed to load admin overview.",
          );
        }
      } finally {
        if (!ignore) setLoading(false);
      }
    }
    void init();
    return () => {
      ignore = true;
    };
  }, []);

  const handleTogglePortalEnabled = async (
    portalId: string,
    nextVal: boolean,
  ) => {
    await API.updatePortal(portalId, { is_enabled: nextVal });
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handlePortalTierChange = async (portalId: string, tier: number) => {
    await API.updatePortal(portalId, { min_tier_level: tier });
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handleTogglePortalCap = async (
    portalId: string,
    field:
      | "supports_scraping"
      | "supports_auto_apply"
      | "supports_profile_sync",
    nextVal: boolean,
  ) => {
    await API.updatePortal(portalId, { [field]: nextVal });
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handleAddPortal = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newPortalKey.trim() || !newPortalName.trim()) return;
    await API.upsertPortal({
      platform_key: newPortalKey.trim().toLowerCase(),
      name: newPortalName.trim(),
      auth_type: "session_cookie",
      domains: newPortalDomains
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      auth_cookie_names: newPortalCookies
        .split(",")
        .map((s) => s.trim())
        .filter(Boolean),
      login_url: newPortalLoginUrl.trim() || null,
      min_tier_level: newPortalTier,
      supports_scraping: false,
      supports_auto_apply: true,
      supports_profile_sync: true,
      is_enabled: true,
    });
    setNewPortalKey("");
    setNewPortalName("");
    setNewPortalDomains("");
    setNewPortalCookies("");
    setNewPortalLoginUrl("");
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handleToggleFlag = async (
    flagKey: string,
    enabled: boolean,
    minTier: number,
  ) => {
    await API.upsertFeatureFlag({
      flag_key: flagKey,
      default_enabled: enabled,
      min_tier_level: minTier,
    });
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handleAddFlag = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newFlagKey.trim()) return;
    await API.upsertFeatureFlag({
      flag_key: newFlagKey.trim(),
      description: newFlagDesc.trim() || newFlagKey.trim(),
      default_enabled: true,
      min_tier_level: newFlagTier,
    });
    setNewFlagKey("");
    setNewFlagDesc("");
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handleUserPlanChange = async (userId: string, planId: string) => {
    await API.updateUserPlan(userId, { plan_id: planId });
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handleGrantOverride = async (userId: string, isEnabled: boolean) => {
    const flagKey =
      overrideFlagByUser[userId] || data?.feature_flags[0]?.flag_key;
    if (!flagKey) return;
    await API.setUserOverride(userId, {
      flag_key: flagKey,
      is_enabled: isEnabled,
      reason: isEnabled ? "Granted by admin" : "Revoked by admin",
    });
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  const handleRemoveOverride = async (userId: string, flagKey: string) => {
    await API.setUserOverride(userId, { flag_key: flagKey, remove: true });
    await loadData();
    if (onEntitlementsChanged) await onEntitlementsChanged();
  };

  if (loading && !data) {
    return (
      <div className="card-luxury p-10 text-center text-sm text-on-surface-variant">
        Loading SaaS Admin Control Plane...
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="card-luxury p-8 text-center text-sm text-error">
        {error || "Admin data unavailable."}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="card-luxury p-6 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="p-2.5 rounded-xl bg-primary-container/15 border border-primary/30 text-primary">
            <Shield className="w-5 h-5" />
          </div>
          <div>
            <h2 className="font-headline-md text-on-surface">
              SaaS Admin — Dynamic Portals, Plans &amp; Feature Flags
            </h2>
            <p className="font-body-sm text-on-surface-variant">
              Control which plan tiers, feature flags, and dynamic portals each
              user can access in real time.
            </p>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void loadData()}
          className="btn-secondary text-xs"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          <span>Refresh Matrix</span>
        </button>
      </div>

      {/* 1. Users & Plan / Override Assignments */}
      <div className="card-luxury p-6 space-y-4">
        <h3 className="font-headline-sm text-on-surface flex items-center gap-2">
          <Users className="w-4 h-4 text-primary" />
          <span>
            SaaS Users, Plan Tiers &amp; Per-User Overrides ({data.users.length}
            )
          </span>
        </h3>

        <div className="overflow-x-auto">
          <table className="w-full text-left font-body-sm">
            <thead>
              <tr className="border-b border-white/10 text-outline text-xs">
                <th className="py-2.5 px-3">User / Master Profile</th>
                <th className="py-2.5 px-3">Role</th>
                <th className="py-2.5 px-3">Subscription Plan</th>
                <th className="py-2.5 px-3">Active Flag Overrides</th>
                <th className="py-2.5 px-3">Grant / Revoke Flag</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {data.users.map((u) => (
                <tr key={u.id}>
                  <td className="py-3 px-3">
                    <div className="font-semibold text-on-surface">
                      {u.full_name || u.email}
                    </div>
                    <div className="text-xs text-outline">{u.email}</div>
                  </td>
                  <td className="py-3 px-3">
                    <span className="chip-luxury font-mono">{u.role}</span>
                  </td>
                  <td className="py-3 px-3">
                    <select
                      value={u.plan_id}
                      onChange={(e) =>
                        void handleUserPlanChange(u.id, e.target.value)
                      }
                      className="input-luxury py-1 px-2.5 text-xs"
                    >
                      {data.plans.map((pl) => (
                        <option key={pl.id} value={pl.id}>
                          Tier {pl.tier_level} · {pl.name}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="py-3 px-3">
                    <div className="flex flex-wrap gap-1.5">
                      {u.overrides.length === 0 && (
                        <span className="text-xs text-outline">
                          Inherits plan
                        </span>
                      )}
                      {u.overrides.map((ovr) => (
                        <button
                          key={ovr.flag_key}
                          type="button"
                          onClick={() =>
                            void handleRemoveOverride(u.id, ovr.flag_key)
                          }
                          className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] border cursor-pointer ${
                            ovr.is_enabled
                              ? "bg-secondary/15 text-secondary border-secondary/35"
                              : "bg-error/15 text-error border-error/35"
                          }`}
                          title="Click to remove override"
                        >
                          {ovr.is_enabled ? (
                            <Check className="w-3 h-3" />
                          ) : (
                            <X className="w-3 h-3" />
                          )}
                          <span>{ovr.flag_key}</span>
                        </button>
                      ))}
                    </div>
                  </td>
                  <td className="py-3 px-3">
                    <div className="flex items-center gap-1.5">
                      <select
                        value={
                          overrideFlagByUser[u.id] ||
                          data.feature_flags[0]?.flag_key ||
                          ""
                        }
                        onChange={(e) =>
                          setOverrideFlagByUser((prev) => ({
                            ...prev,
                            [u.id]: e.target.value,
                          }))
                        }
                        className="input-luxury py-1 px-2 text-xs max-w-44"
                      >
                        {data.feature_flags.map((fl) => (
                          <option key={fl.flag_key} value={fl.flag_key}>
                            {fl.flag_key}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        onClick={() => void handleGrantOverride(u.id, true)}
                        className="btn-secondary py-1 px-2 text-[11px] text-secondary"
                      >
                        Allow
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleGrantOverride(u.id, false)}
                        className="btn-secondary py-1 px-2 text-[11px] text-error"
                      >
                        Block
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* 2. Dynamic Portal Catalog Manager */}
      <div className="card-luxury p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-headline-sm text-on-surface flex items-center gap-2">
            <Globe2 className="w-4 h-4 text-primary" />
            <span>Dynamic Portal Catalog ({data.portals.length})</span>
          </h3>
          <span className="text-xs text-outline">
            Add or gate portals in DB — web feed &amp; Chrome extension sync
            dynamically
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left font-body-sm">
            <thead>
              <tr className="border-b border-white/10 text-outline text-xs">
                <th className="py-2.5 px-3">Portal</th>
                <th className="py-2.5 px-3">Min Tier</th>
                <th className="py-2.5 px-3">Flag Key</th>
                <th className="py-2.5 px-3">Scrape</th>
                <th className="py-2.5 px-3">Auto-Apply</th>
                <th className="py-2.5 px-3">Profile Sync</th>
                <th className="py-2.5 px-3">Global Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/6">
              {data.portals.map((pt) => (
                <tr key={pt.id}>
                  <td className="py-2.5 px-3">
                    <div className="font-semibold text-on-surface">
                      {pt.name}
                    </div>
                    <div className="text-[11px] text-outline font-mono">
                      {pt.platform_key}
                    </div>
                  </td>
                  <td className="py-2.5 px-3">
                    <select
                      value={pt.min_tier_level}
                      onChange={(e) =>
                        void handlePortalTierChange(
                          pt.id,
                          Number(e.target.value),
                        )
                      }
                      className="input-luxury py-1 px-2 text-xs"
                    >
                      <option value={1}>Tier 1 (Free)</option>
                      <option value={2}>Tier 2 (Pro)</option>
                      <option value={3}>Tier 3 (Enterprise)</option>
                    </select>
                  </td>
                  <td className="py-2.5 px-3 font-mono text-xs text-outline">
                    {pt.feature_flag_key}
                  </td>
                  <td className="py-2.5 px-3">
                    <input
                      type="checkbox"
                      checked={pt.supports_scraping}
                      onChange={(e) =>
                        void handleTogglePortalCap(
                          pt.id,
                          "supports_scraping",
                          e.target.checked,
                        )
                      }
                      className="checkbox-luxury"
                    />
                  </td>
                  <td className="py-2.5 px-3">
                    <input
                      type="checkbox"
                      checked={pt.supports_auto_apply}
                      onChange={(e) =>
                        void handleTogglePortalCap(
                          pt.id,
                          "supports_auto_apply",
                          e.target.checked,
                        )
                      }
                      className="checkbox-luxury"
                    />
                  </td>
                  <td className="py-2.5 px-3">
                    <input
                      type="checkbox"
                      checked={pt.supports_profile_sync}
                      onChange={(e) =>
                        void handleTogglePortalCap(
                          pt.id,
                          "supports_profile_sync",
                          e.target.checked,
                        )
                      }
                      className="checkbox-luxury"
                    />
                  </td>
                  <td className="py-2.5 px-3">
                    <button
                      type="button"
                      onClick={() =>
                        void handleTogglePortalEnabled(pt.id, !pt.is_enabled)
                      }
                      className={`chip-luxury cursor-pointer ${
                        pt.is_enabled
                          ? "bg-secondary/15 border-secondary/35 text-secondary"
                          : "bg-error/15 border-error/35 text-error"
                      }`}
                    >
                      {pt.is_enabled ? "Enabled" : "Disabled"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* Add New Dynamic Portal Form */}
        <form
          onSubmit={(e) => void handleAddPortal(e)}
          className="pt-4 border-t border-white/10 grid grid-cols-1 sm:grid-cols-6 gap-2.5"
        >
          <input
            type="text"
            placeholder="key (e.g. wellfound)"
            value={newPortalKey}
            onChange={(e) => setNewPortalKey(e.target.value)}
            className="input-luxury text-xs"
            required
          />
          <input
            type="text"
            placeholder="Name (e.g. Wellfound)"
            value={newPortalName}
            onChange={(e) => setNewPortalName(e.target.value)}
            className="input-luxury text-xs"
            required
          />
          <input
            type="text"
            placeholder="domains comma-sep"
            value={newPortalDomains}
            onChange={(e) => setNewPortalDomains(e.target.value)}
            className="input-luxury text-xs"
          />
          <input
            type="text"
            placeholder="auth cookies comma-sep"
            value={newPortalCookies}
            onChange={(e) => setNewPortalCookies(e.target.value)}
            className="input-luxury text-xs"
          />
          <input
            type="url"
            placeholder="https://wellfound.com/login"
            value={newPortalLoginUrl}
            onChange={(e) => setNewPortalLoginUrl(e.target.value)}
            className="input-luxury text-xs"
          />
          <div className="flex gap-2">
            <select
              value={newPortalTier}
              onChange={(e) => setNewPortalTier(Number(e.target.value))}
              className="input-luxury text-xs px-2"
            >
              <option value={1}>T1</option>
              <option value={2}>T2</option>
              <option value={3}>T3</option>
            </select>
            <button
              type="submit"
              className="btn-primary text-xs px-3 whitespace-nowrap"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add</span>
            </button>
          </div>
        </form>
      </div>

      {/* 3. Global Feature Flags */}
      <div className="card-luxury p-6 space-y-4">
        <h3 className="font-headline-sm text-on-surface flex items-center gap-2">
          <Flag className="w-4 h-4 text-primary" />
          <span>Feature Flags ({data.feature_flags.length})</span>
        </h3>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {data.feature_flags.map((fl) => (
            <div
              key={fl.id}
              className="bg-input-base border border-white/10 rounded-xl p-3.5 flex items-center justify-between gap-3"
            >
              <div className="min-w-0">
                <div className="font-mono text-xs font-semibold text-on-surface truncate">
                  {fl.flag_key}
                </div>
                <div className="text-[11px] text-outline truncate mt-0.5">
                  {fl.description || "Platform feature flag"} · Tier{" "}
                  {fl.min_tier_level}+
                </div>
              </div>

              <button
                type="button"
                onClick={() =>
                  void handleToggleFlag(
                    fl.flag_key,
                    !fl.default_enabled,
                    fl.min_tier_level,
                  )
                }
                className={`chip-luxury shrink-0 cursor-pointer ${
                  fl.default_enabled
                    ? "bg-secondary/15 border-secondary/35 text-secondary"
                    : "bg-white/5 border-white/10 text-outline"
                }`}
              >
                {fl.default_enabled ? "ON" : "OFF"}
              </button>
            </div>
          ))}
        </div>

        <form
          onSubmit={(e) => void handleAddFlag(e)}
          className="pt-3 border-t border-white/10 flex flex-wrap gap-2.5"
        >
          <input
            type="text"
            placeholder="flag_key (e.g. custom_webhook_alerts)"
            value={newFlagKey}
            onChange={(e) => setNewFlagKey(e.target.value)}
            className="input-luxury text-xs flex-1 min-w-52"
            required
          />
          <input
            type="text"
            placeholder="Description"
            value={newFlagDesc}
            onChange={(e) => setNewFlagDesc(e.target.value)}
            className="input-luxury text-xs flex-1 min-w-52"
          />
          <select
            value={newFlagTier}
            onChange={(e) => setNewFlagTier(Number(e.target.value))}
            className="input-luxury text-xs"
          >
            <option value={1}>Min Tier 1</option>
            <option value={2}>Min Tier 2</option>
            <option value={3}>Min Tier 3</option>
          </select>
          <button type="submit" className="btn-primary text-xs">
            <Plus className="w-3.5 h-3.5" />
            <span>Create Flag</span>
          </button>
        </form>
      </div>
    </div>
  );
};
