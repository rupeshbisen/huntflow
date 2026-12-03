"use client";

import React, { useEffect, useRef, useState } from "react";
import { JobListing, DiscoveredJobSummary, PlatformConnection } from "../types";
import {
  Sparkles,
  MapPin,
  DollarSign,
  Building2,
  Play,
  BookOpen,
  Briefcase,
  Filter,
  Search,
  ExternalLink,
  X,
  ArrowUpDown,
  Target,
  CheckCircle2,
  Layers,
  Lock,
  Clock,
} from "lucide-react";

function formatPostedAgo(postedAt?: string | null): string | null {
  if (!postedAt) return null;
  const ts = new Date(postedAt).getTime();
  if (Number.isNaN(ts)) return null;
  const diffMs = Math.max(0, Date.now() - ts);
  const mins = Math.floor(diffMs / 60000);
  if (mins < 60) return mins <= 2 ? "Just posted" : `${mins}m ago`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.floor(hours / 24);
  if (days < 7) return `${days}d ago`;
  const weeks = Math.floor(days / 7);
  if (weeks < 5) return `${weeks}w ago`;
  return new Date(ts).toLocaleDateString();
}

function matchesFreshnessWindow(
  postedAt: string | null | undefined,
  createdAt: string | undefined,
  windowKey: string,
): boolean {
  if (windowKey === "any") return true;
  const hoursMap: Record<string, number> = { "24h": 24, "3d": 72, "7d": 168 };
  const maxHours = hoursMap[windowKey];
  if (!maxHours) return true;
  const ref = postedAt || createdAt;
  if (!ref) return true;
  const ts = new Date(ref).getTime();
  if (Number.isNaN(ts)) return true;
  return Date.now() - ts <= maxHours * 3600 * 1000;
}

interface JobFeedProps {
  jobs: JobListing[];
  platforms?: PlatformConnection[];
  onAutoApply: (job: JobListing, reviewMode: boolean) => void;
  onAutoApplyBatch?: (jobIds: string[]) => void;
  onOpenInterviewPrep: (job: JobListing) => void;
  onScrapeJobs: (keyword: string, platform?: string, freshness?: string) => void;
  scraping: boolean;
  defaultFreshness?: string;
  defaultKeyword?: string;
  onTriggerHunt?: () => void;
  recentDiscovered?: DiscoveredJobSummary[];
  onDismissRecent?: () => void;
}

export const JobFeed: React.FC<JobFeedProps> = ({
  jobs,
  platforms: dynamicPlatforms = [],
  onAutoApply,
  onAutoApplyBatch,
  onOpenInterviewPrep,
  onScrapeJobs,
  scraping,
  defaultFreshness = "3d",
  defaultKeyword = "",
  onTriggerHunt,
  recentDiscovered = [],
  onDismissRecent,
}) => {
  const [selectedPlatform, setSelectedPlatform] = useState<string>("All");
  const [showAllPlatforms, setShowAllPlatforms] = useState<boolean>(false);
  const [minScore, setMinScore] = useState<number>(60);
  const [freshnessFilter, setFreshnessFilter] = useState<"any" | "24h" | "3d" | "7d">("any");
  const [scrapeFreshnessOverride, setScrapeFreshnessOverride] = useState<string | null>(null);
  const scrapeFreshness = scrapeFreshnessOverride ?? defaultFreshness ?? "3d";
  const [searchKeywordOverride, setSearchKeywordOverride] = useState<string | null>(null);
  const searchKeyword = searchKeywordOverride ?? defaultKeyword ?? "";
  const [sortBy, setSortBy] = useState<"match" | "newest">("match");
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (
        e.key === "/" &&
        !e.metaKey &&
        !e.ctrlKey &&
        !e.altKey &&
        document.activeElement?.tagName !== "INPUT" &&
        document.activeElement?.tagName !== "TEXTAREA" &&
        document.activeElement?.tagName !== "SELECT"
      ) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const portalMetaMap = new Map(
    dynamicPlatforms.map((p) => [p.name.toLowerCase(), p]),
  );

  const platforms =
    dynamicPlatforms.length > 0
      ? ["All", ...dynamicPlatforms.map((p) => p.name)]
      : [
          "All",
          ...Array.from(new Set(jobs.map((j) => j.platform).filter(Boolean))),
        ];

  const getPlatformCount = (platformName: string) =>
    platformName === "All"
      ? jobs.length
      : jobs.filter(
          (j) => j.platform.toLowerCase() === platformName.toLowerCase(),
        ).length;

  const visiblePlatforms = showAllPlatforms
    ? platforms
    : platforms.filter(
        (p) => p === "All" || p === selectedPlatform || getPlatformCount(p) > 0,
      );

  const hiddenPlatformCount = platforms.length - visiblePlatforms.length;

  const filteredJobs = jobs.filter((job) => {
    const matchesPlatform =
      selectedPlatform === "All" ||
      job.platform.toLowerCase() === selectedPlatform.toLowerCase();
    const matchesScore = (job.match_score || 0) >= minScore;
    const matchesFresh = matchesFreshnessWindow(
      job.posted_at,
      job.created_at,
      freshnessFilter,
    );
    return matchesPlatform && matchesScore && matchesFresh;
  });

  const sortedJobs = [...filteredJobs].sort((a, b) => {
    if (sortBy === "newest") {
      const ta = (a.posted_at || a.created_at) ? new Date((a.posted_at || a.created_at)!).getTime() : 0;
      const tb = (b.posted_at || b.created_at) ? new Date((b.posted_at || b.created_at)!).getTime() : 0;
      if (tb !== ta) return tb - ta;
    }
    return (b.match_score || 0) - (a.match_score || 0);
  });

  const eligibleTopIds = sortedJobs
    .filter((j) => j.status !== "APPLIED")
    .slice(0, 5)
    .map((j) => j.id);

  const highFitCount = jobs.filter((j) => (j.match_score || 0) >= 80).length;
  const appliedCount = jobs.filter((j) => j.status === "APPLIED").length;
  const topScore = jobs.reduce(
    (max, j) => Math.max(max, j.match_score || 0),
    0,
  );

  const getScoreTone = (score: number) => {
    if (score >= 80) {
      return {
        badge: "bg-secondary/15 text-secondary border-secondary/35",
        bar: "bg-gradient-to-r from-emerald-500 to-emerald-300",
      };
    }
    if (score >= 65) {
      return {
        badge: "bg-primary-container/15 text-primary border-primary/35",
        bar: "bg-gradient-to-r from-[#df8a58] to-[#f5be99]",
      };
    }
    return {
      badge: "bg-white/5 text-on-surface-variant border-white/10",
      bar: "bg-slate-500",
    };
  };

  return (
    <div className="space-y-5">
      {/* Focus KPI Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="card-luxury px-4 py-3.5 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-outline">Matched Feed</p>
            <p className="text-xl font-bold font-mono text-on-surface mt-0.5">
              {sortedJobs.length}
              <span className="text-xs font-normal text-outline ml-1.5">
                / {jobs.length}
              </span>
            </p>
          </div>
          <div className="p-2 rounded-xl bg-white/5 border border-white/10 text-on-surface-variant">
            <Layers className="w-4 h-4" />
          </div>
        </div>

        <div className="card-luxury px-4 py-3.5 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-outline">
              High Fit (80%+)
            </p>
            <p className="text-xl font-bold font-mono text-secondary mt-0.5">
              {highFitCount}
            </p>
          </div>
          <div className="p-2 rounded-xl bg-secondary/10 border border-secondary/25 text-secondary">
            <Target className="w-4 h-4" />
          </div>
        </div>

        <div className="card-luxury px-4 py-3.5 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-outline">
              Best Match Score
            </p>
            <p className="text-xl font-bold font-mono text-primary mt-0.5">
              {topScore > 0 ? `${topScore.toFixed(1)}%` : "—"}
            </p>
          </div>
          <div className="p-2 rounded-xl bg-primary-container/15 border border-primary/25 text-primary">
            <Sparkles className="w-4 h-4" />
          </div>
        </div>

        <div className="card-luxury px-4 py-3.5 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-outline">Auto-Applied</p>
            <p className="text-xl font-bold font-mono text-tertiary mt-0.5">
              {appliedCount}
            </p>
          </div>
          <div className="p-2 rounded-xl bg-tertiary/10 border border-tertiary/25 text-tertiary">
            <CheckCircle2 className="w-4 h-4" />
          </div>
        </div>
      </div>

      {/* Focused Search, Ingest & Filter Bar */}
      <div className="card-luxury p-4 lg:p-5 space-y-4">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onScrapeJobs(
              searchKeyword,
              selectedPlatform !== "All" ? selectedPlatform : undefined,
              scrapeFreshness,
            );
          }}
          className="flex flex-wrap items-center gap-2.5"
        >
          <div className="relative flex-1 min-w-64">
            <Search className="absolute left-3.5 top-1/2 -translate-y-1/2 w-4 h-4 text-outline pointer-events-none" />
            <input
              ref={searchInputRef}
              type="text"
              value={searchKeyword}
              onChange={(e) => setSearchKeywordOverride(e.target.value)}
              placeholder="Role, stack, or keyword (e.g. Python, Full Stack, DevOps)..."
              aria-label="Job ingest keyword"
              className="w-full input-luxury pl-11 pr-12 py-2.5 text-sm"
            />
            <kbd className="hidden sm:inline-flex items-center px-1.5 py-0.5 text-[10px] font-mono text-outline bg-white/5 border border-white/10 rounded absolute right-3 top-1/2 -translate-y-1/2">
              /
            </kbd>
          </div>

          <select
            aria-label="Scrape freshness filter"
            value={scrapeFreshness}
            onChange={(e) => setScrapeFreshnessOverride(e.target.value)}
            className="input-luxury py-2.5 text-xs"
            title="Freshness filter applied when scraping portals"
          >
            <option value="24h">Past 24h</option>
            <option value="3d">Past 3 days</option>
            <option value="7d">Past 7 days</option>
            <option value="any">Any time</option>
          </select>

          <button
            type="submit"
            disabled={scraping}
            className="btn-primary whitespace-nowrap"
          >
            <Sparkles
              className={`w-3.5 h-3.5 ${scraping ? "animate-spin" : ""}`}
            />
            <span>{scraping ? "Ingesting..." : "Ingest Jobs"}</span>
          </button>

          {onAutoApplyBatch && eligibleTopIds.length > 0 && (
            <button
              type="button"
              onClick={() => onAutoApplyBatch(eligibleTopIds)}
              className="btn-secondary whitespace-nowrap border-secondary/35 text-secondary"
              title="Start autonomous apply agent across all connected & unlocked portals"
            >
              <Play className="w-3.5 h-3.5" />
              <span>Auto-Apply All Portals</span>
            </button>
          )}

          {onTriggerHunt && (
            <button
              type="button"
              onClick={onTriggerHunt}
              className="btn-secondary whitespace-nowrap"
            >
              <Play className="w-3.5 h-3.5 text-primary" />
              <span>Autonomous Hunt</span>
            </button>
          )}
        </form>

        <div className="luxury-separator" />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs text-outline mr-1 flex items-center gap-1.5 font-medium">
              <Filter className="w-3.5 h-3.5 text-primary" />
              <span>Sources:</span>
            </span>

            {visiblePlatforms.map((p) => {
              const isFreelance =
                p === "Upwork" || p.toLowerCase().includes("upwork");
              const count = getPlatformCount(p);
              const isSelected = selectedPlatform === p;
              const meta = portalMetaMap.get(p.toLowerCase());
              const isLocked = meta ? meta.has_access === false : false;

              return (
                <button
                  key={p}
                  type="button"
                  onClick={() => setSelectedPlatform(p)}
                  title={
                    isLocked ? meta?.locked_reason || "Plan locked" : undefined
                  }
                  className={`chip-luxury cursor-pointer ${isSelected ? "selected" : ""} ${isLocked ? "opacity-65" : ""}`}
                >
                  {isLocked && <Lock className="w-3 h-3 text-outline" />}
                  {!isLocked && isFreelance && (
                    <Briefcase className="w-3 h-3 text-primary" />
                  )}
                  <span>{p}</span>
                  {count > 0 && (
                    <span
                      className={`text-[10px] px-1.5 py-0 rounded font-mono ${
                        isSelected
                          ? "bg-primary/20 text-primary"
                          : "bg-white/5 text-outline"
                      }`}
                    >
                      {count}
                    </span>
                  )}
                </button>
              );
            })}

            {(hiddenPlatformCount > 0 || showAllPlatforms) && (
              <button
                type="button"
                onClick={() => setShowAllPlatforms((prev) => !prev)}
                className="text-[11px] font-medium text-outline hover:text-primary px-2 py-1 rounded-lg hover:bg-white/5 transition-colors cursor-pointer"
              >
                {showAllPlatforms
                  ? "Hide empty"
                  : `+${hiddenPlatformCount} more`}
              </button>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3 ml-auto">
            <div className="flex items-center gap-1 bg-input-base/70 p-0.5 rounded-xl border border-white/10">
              {(
                [
                  { id: "any", label: "All dates" },
                  { id: "24h", label: "24h" },
                  { id: "3d", label: "3d" },
                  { id: "7d", label: "7d" },
                ] as const
              ).map((fw) => (
                <button
                  key={fw.id}
                  type="button"
                  onClick={() => setFreshnessFilter(fw.id)}
                  className={`px-2 py-1 rounded-lg text-[11px] font-medium transition-colors cursor-pointer ${
                    freshnessFilter === fw.id
                      ? "bg-primary-container/25 text-primary border border-primary/35"
                      : "text-outline hover:text-on-surface"
                  }`}
                >
                  {fw.label}
                </button>
              ))}
            </div>

            <button
              type="button"
              onClick={() => setSortBy(sortBy === "match" ? "newest" : "match")}
              className="chip-luxury cursor-pointer"
              title="Toggle sort order between highest match score and newest posted"
            >
              <ArrowUpDown className="w-3 h-3 text-primary" />
              <span>{sortBy === "match" ? "Highest Match" : "Newest"}</span>
            </button>

            <label className="flex items-center gap-2.5 text-xs text-outline">
              <span>
                Min Fit: <b className="text-primary font-mono">{minScore}%</b>
              </span>
              <input
                type="range"
                min="40"
                max="95"
                step="5"
                value={minScore}
                onChange={(e) => setMinScore(Number(e.target.value))}
                className="w-24 accent-[#e39364] cursor-pointer"
              />
            </label>
          </div>
        </div>
      </div>

      {/* Latest Positions Found by Agent */}
      {recentDiscovered.length > 0 && (
        <div className="card-luxury p-5 space-y-3.5 border-primary/30 bg-primary-container/4">
          <div className="flex items-center justify-between gap-3 pb-2.5 border-b border-white/10">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-primary" />
              <h3 className="font-headline-sm text-on-surface">
                Latest Positions Found by Agent ({recentDiscovered.length})
              </h3>
            </div>
            {onDismissRecent && (
              <button
                type="button"
                onClick={onDismissRecent}
                className="text-outline hover:text-on-surface p-1 rounded-lg hover:bg-white/5 transition-colors cursor-pointer"
                title="Dismiss latest discovery summary"
              >
                <X className="w-4 h-4" />
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {recentDiscovered.map((item) => {
              const fullJob = jobs.find((j) => j.id === item.id);
              const applyTarget: JobListing = fullJob || {
                ...item,
                tags: [],
                status: (item.status as JobListing["status"]) || "DISCOVERED",
              };

              return (
                <div
                  key={item.id}
                  tabIndex={0}
                  className="bg-input-base border hover:border-primary/40 focus-visible:border-primary rounded-xl p-3.5 flex flex-col justify-between gap-2.5 transition-colors"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="chip-luxury">{item.platform}</span>
                      <span className="text-xs font-mono font-semibold text-secondary">
                        {item.match_score}% fit
                      </span>
                    </div>
                    <h4 className="font-semibold text-sm text-on-surface line-clamp-1">
                      {item.title}
                    </h4>
                    <p className="text-xs text-on-surface-variant truncate mt-0.5">
                      {item.company} · {item.location} ({item.workplace_type})
                    </p>
                  </div>

                  <div className="flex items-center gap-2 pt-2 border-t border-white/10">
                    <button
                      type="button"
                      onClick={() => onAutoApply(applyTarget, false)}
                      className="btn-primary flex-1 py-1.5 text-xs"
                    >
                      <Play className="w-3 h-3" />
                      <span>Auto-Apply</span>
                    </button>
                    {item.apply_url && (
                      <a
                        href={item.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-secondary py-1.5 px-2.5 text-xs"
                        title="Open Original Job Posting"
                      >
                        <ExternalLink className="w-3.5 h-3.5 text-primary" />
                      </a>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Jobs Grid or Empty State */}
      {sortedJobs.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {sortedJobs.map((job) => {
            const isFreelance =
              job.platform.toLowerCase() === "upwork" ||
              job.job_type === "Freelance";
            const matchPercent = Math.round((job.match_score || 0) * 10) / 10;
            const tone = getScoreTone(matchPercent);

            return (
              <article
                key={job.id}
                tabIndex={0}
                className="card-luxury card-luxury-hover p-5 flex flex-col justify-between group"
              >
                <div>
                  {/* Header Badges + Match Percentage */}
                  <div className="flex items-center justify-between gap-2 mb-2.5">
                    <div className="flex items-center gap-1.5">
                      <span className="chip-luxury">{job.platform}</span>
                      {job.status && job.status !== "DISCOVERED" && (
                        <span className="chip-luxury bg-secondary/15 text-secondary border-secondary/35">
                          {job.status}
                        </span>
                      )}
                    </div>

                    <span
                      className={`inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-xs font-mono font-semibold border ${tone.badge}`}
                    >
                      <Sparkles className="w-3 h-3" />
                      {matchPercent}% Match
                    </span>
                  </div>

                  {/* Clean Slim Match Fit Bar */}
                  <div className="w-full h-1 rounded-full bg-white/5 overflow-hidden mb-3.5">
                    <div
                      className={`h-full rounded-full ${tone.bar}`}
                      style={{
                        width: `${Math.min(100, Math.max(4, matchPercent))}%`,
                      }}
                    />
                  </div>

                  {/* Title & Company */}
                  <h3 className="text-base font-semibold text-on-surface group-hover:text-primary transition-colors leading-snug line-clamp-2">
                    {job.title}
                  </h3>
                  <p className="text-xs text-on-surface-variant flex items-center gap-1.5 mt-1.5 font-medium">
                    <Building2 className="w-3.5 h-3.5 text-primary shrink-0" />
                    <span className="truncate">{job.company}</span>
                  </p>

                  {/* Location, Posted Date & Compensation */}
                  <div className="flex flex-wrap items-center gap-3 text-xs text-outline mt-2">
                    <span className="flex items-center gap-1 min-w-0">
                      <MapPin className="w-3.5 h-3.5 text-outline shrink-0" />
                      <span className="truncate">
                        {job.location || "Remote"}
                      </span>
                    </span>
                    {(() => {
                      const postedLabel = formatPostedAgo(job.posted_at);
                      if (postedLabel) {
                        return (
                          <span
                            className="flex items-center gap-1 text-primary/90 font-medium"
                            title={`Listed on ${new Date(job.posted_at!).toLocaleString()}`}
                          >
                            <Clock className="w-3 h-3 shrink-0" />
                            <span>{postedLabel}</span>
                          </span>
                        );
                      }
                      const fetchedLabel = formatPostedAgo(job.created_at);
                      return fetchedLabel ? (
                        <span
                          className="flex items-center gap-1 text-outline/80"
                          title="Portal did not expose a listing date; showing discovery time"
                        >
                          <Clock className="w-3 h-3 shrink-0" />
                          <span>Found {fetchedLabel}</span>
                        </span>
                      ) : null;
                    })()}
                    {job.salary_min && (
                      <span className="flex items-center gap-1 text-secondary font-medium font-mono">
                        <DollarSign className="w-3.5 h-3.5" />
                        <span>
                          {isFreelance
                            ? `$${job.salary_min}/hr`
                            : `$${(job.salary_min / 1000).toFixed(0)}k - $${(job.salary_max! / 1000).toFixed(0)}k`}
                        </span>
                      </span>
                    )}
                  </div>

                  {/* Tags */}
                  {(job.tags || []).length > 0 && (
                    <div className="flex flex-wrap gap-1.5 mt-3">
                      {(job.tags || []).slice(0, 3).map((tag) => (
                        <span
                          key={tag}
                          className="text-[11px] py-0.5 px-2 rounded-md bg-white/4 text-on-surface-variant border border-white/8"
                        >
                          {tag}
                        </span>
                      ))}
                    </div>
                  )}

                  {/* Concise AI Reasoning Preview */}
                  {job.match_reason && (
                    <p className="text-xs text-outline mt-3 line-clamp-2 bg-input-base/90 px-3 py-2 rounded-xl border border-white/6 leading-relaxed">
                      {job.match_reason}
                    </p>
                  )}
                </div>

                {/* Action Buttons */}
                <div className="flex items-center gap-2 mt-4 pt-3.5 border-t border-white/8">
                  <button
                    type="button"
                    onClick={() => onAutoApply(job, false)}
                    className="btn-primary flex-1 py-2 text-xs"
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>{isFreelance ? "Send Proposal" : "Auto-Apply"}</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => onOpenInterviewPrep(job)}
                    className="btn-secondary py-2 px-3 text-xs"
                    title="View AI Interview & Proposal Prep"
                    aria-label={`Interview prep for ${job.title}`}
                  >
                    <BookOpen className="w-3.5 h-3.5 text-primary" />
                  </button>

                  {job.apply_url && (
                    <a
                      href={job.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-secondary py-2 px-3 text-xs"
                      title="Open Original Job Posting"
                      aria-label={`Open posting for ${job.title}`}
                    >
                      <ExternalLink className="w-3.5 h-3.5 text-on-surface-variant" />
                    </a>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <div className="card-luxury p-10 text-center space-y-3">
          <div className="w-12 h-12 rounded-2xl bg-input-base border border-white/10 flex items-center justify-center mx-auto text-primary">
            <Search className="w-5 h-5" />
          </div>
          <h4 className="font-headline-sm text-on-surface">
            No Requisitions Match Your Filter
          </h4>
          <p className="font-body-sm text-on-surface-variant max-w-md mx-auto leading-relaxed">
            No active positions match {minScore}%+ fit on {selectedPlatform}.
            Lower the Min Fit slider or ingest fresh positions above.
          </p>
        </div>
      )}
    </div>
  );
};
