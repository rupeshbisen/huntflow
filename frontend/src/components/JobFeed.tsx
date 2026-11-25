"use client";

import React, { useState } from "react";
import { JobListing, DiscoveredJobSummary } from "../types";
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
} from "lucide-react";

interface JobFeedProps {
  jobs: JobListing[];
  onAutoApply: (job: JobListing, reviewMode: boolean) => void;
  onOpenInterviewPrep: (job: JobListing) => void;
  onScrapeJobs: (keyword: string, platform?: string) => void;
  scraping: boolean;
  onTriggerHunt?: () => void;
  recentDiscovered?: DiscoveredJobSummary[];
  onDismissRecent?: () => void;
}

export const JobFeed: React.FC<JobFeedProps> = ({
  jobs,
  onAutoApply,
  onOpenInterviewPrep,
  onScrapeJobs,
  scraping,
  onTriggerHunt,
  recentDiscovered = [],
  onDismissRecent,
}) => {
  const [selectedPlatform, setSelectedPlatform] = useState<string>("All");
  const [minScore, setMinScore] = useState<number>(60);
  const [searchKeyword, setSearchKeyword] =
    useState<string>("Software Engineer");
  const [sortBy, setSortBy] = useState<"match" | "newest">("match");

  const platforms = [
    "All",
    "Greenhouse",
    "Lever",
    "Remotive",
    "Arbeitnow",
    "LinkedIn",
    "Indeed",
    "Glassdoor",
    "Jobright",
    "Monster",
    "Naukri",
    "WorkIndia",
    "Upwork",
  ];

  const filteredJobs = jobs.filter((job) => {
    const matchesPlatform =
      selectedPlatform === "All" ||
      job.platform.toLowerCase() === selectedPlatform.toLowerCase();
    const matchesScore = (job.match_score || 0) >= minScore;
    return matchesPlatform && matchesScore;
  });

  const sortedJobs = [...filteredJobs].sort((a, b) => {
    if (sortBy === "newest") {
      const ta = a.created_at ? new Date(a.created_at).getTime() : 0;
      const tb = b.created_at ? new Date(b.created_at).getTime() : 0;
      if (tb !== ta) return tb - ta;
    }
    return (b.match_score || 0) - (a.match_score || 0);
  });

  return (
    <div className="space-y-6">
      {/* Top Filter and Ingest Controls - Espresso Velvet Card */}
      <div className="card-luxury p-6 lg:p-8 space-y-6">
        {/* Row 1: Search keyword, Ingest, and 1-Click Hunt */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-70">
            <Search className="absolute left-4 top-3.5 w-4 h-4 text-secondary-accent" />
            <input
              type="text"
              value={searchKeyword}
              onChange={(e) => setSearchKeyword(e.target.value)}
              placeholder="Target role, skill, or project keyword (e.g. Full Stack, Python, DevOps)..."
              className="w-full input-luxury pl-11 pr-4 py-3"
            />
          </div>

          <button
            onClick={() =>
              onScrapeJobs(
                searchKeyword,
                selectedPlatform !== "All" ? selectedPlatform : undefined,
              )
            }
            disabled={scraping}
            className="btn-primary whitespace-nowrap"
          >
            <Sparkles
              className={`w-3.5 h-3.5 ${scraping ? "animate-spin" : ""}`}
            />
            <span>{scraping ? "Ingesting..." : "Ingest Positions"}</span>
          </button>

          {onTriggerHunt && (
            <button
              onClick={onTriggerHunt}
              className="btn-secondary whitespace-nowrap"
            >
              <Play className="w-3.5 h-3.5 text-primary" />
              <span>1-Click Autonomous Hunt</span>
            </button>
          )}
        </div>

        {/* Thin Luxury Separator */}
        <div className="luxury-separator" />

        {/* Row 2: Platform Filter Pills & Min Score Slider */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-label-sm text-outline mr-1 flex items-center gap-1.5 font-medium">
              <Filter className="w-3.5 h-3.5 text-secondary-accent" />
              <span>Platform:</span>
            </span>
            {platforms.map((p) => {
              const isFreelance = p === "Upwork";
              const count =
                p === "All"
                  ? jobs.length
                  : jobs.filter(
                      (j) => j.platform.toLowerCase() === p.toLowerCase(),
                    ).length;
              const isSelected = selectedPlatform === p;

              return (
                <button
                  key={p}
                  onClick={() => setSelectedPlatform(p)}
                  className={`chip-luxury cursor-pointer ${isSelected ? "selected" : ""}`}
                >
                  {isFreelance && (
                    <Briefcase className="w-3 h-3 text-primary" />
                  )}
                  <span>{p}</span>
                  {count > 0 && (
                    <span
                      className={`text-[9.5px] px-1.5 py-0.2 rounded-full font-mono ${
                        isSelected
                          ? "bg-neutral-dark text-primary-container"
                          : "bg-neutral-dark text-outline"
                      }`}
                    >
                      {count}
                    </span>
                  )}
                </button>
              );
            })}
          </div>

          <div className="flex flex-wrap items-center gap-4 ml-auto">
            <div className="flex items-center gap-1.5">
              <ArrowUpDown className="w-3.5 h-3.5 text-secondary-accent" />
              <button
                type="button"
                onClick={() =>
                  setSortBy(sortBy === "match" ? "newest" : "match")
                }
                className="chip-luxury cursor-pointer"
                title="Toggle sort order between highest match score and newest discovered"
              >
                <span>
                  Sort: {sortBy === "match" ? "Highest Match" : "Newest"}
                </span>
              </button>
            </div>

            <div className="flex items-center gap-3">
              <span className="font-label-sm text-outline">
                Min Match: <b className="text-primary font-mono">{minScore}%</b>
              </span>
              <input
                type="range"
                min="40"
                max="95"
                step="5"
                value={minScore}
                onChange={(e) => setMinScore(Number(e.target.value))}
                className="w-24 accent-primary-container cursor-pointer"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Latest Positions Found by Agent */}
      {recentDiscovered.length > 0 && (
        <div className="card-luxury p-6 space-y-4 border-primary-container/40">
          <div className="flex items-center justify-between gap-3 pb-3 border-b border-tertiary-accent/35">
            <div className="flex items-center gap-2.5">
              <Sparkles className="w-4 h-4 text-primary-container" />
              <h3 className="font-headline-sm text-on-surface">
                Latest Positions Found by Agent ({recentDiscovered.length})
              </h3>
            </div>
            {onDismissRecent && (
              <button
                type="button"
                onClick={onDismissRecent}
                className="text-outline hover:text-on-surface p-1 rounded-lg transition-colors"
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
                status:
                  (item.status as JobListing["status"]) || "DISCOVERED",
              };

              return (
                <div
                  key={item.id}
                  className="bg-input-base border border-tertiary-accent/50 rounded-2xl p-4 flex flex-col justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <span className="chip-luxury">{item.platform}</span>
                      <span className="text-xs font-mono font-semibold text-primary">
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

                  <div className="flex items-center gap-2 pt-2 border-t border-tertiary-accent/25">
                    <button
                      type="button"
                      onClick={() => onAutoApply(applyTarget, false)}
                      className="btn-primary flex-1 py-1.5 text-[11px]"
                    >
                      <Play className="w-3 h-3" />
                      <span>Auto-Apply</span>
                    </button>
                    {item.apply_url && (
                      <a
                        href={item.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn-secondary py-1.5 px-2.5 text-[11px]"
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
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
          {sortedJobs.map((job) => {
            const isFreelance =
              job.platform.toLowerCase() === "upwork" ||
              job.job_type === "Freelance";
            const matchPercent = job.match_score || 0;
            // Sensory tasting strip nuance level (1 to 5 capsules)
            const activeSegments = Math.max(
              1,
              Math.min(5, Math.round(matchPercent / 20)),
            );

            return (
              <div
                key={job.id}
                className="card-luxury card-luxury-hover p-7 flex flex-col justify-between group"
              >
                <div>
                  {/* Header Badges */}
                  <div className="flex items-center justify-between mb-4">
                    <div className="flex items-center gap-1.5">
                      <span className="chip-luxury">{job.platform}</span>
                      {job.status && job.status !== "DISCOVERED" && (
                        <span className="chip-luxury bg-primary-container/15 text-primary-container border-primary-container/40">
                          {job.status}
                        </span>
                      )}
                    </div>

                    {/* Match Score Badge with Bespoke Tasting Strip */}
                    <div className="flex items-center gap-2">
                      <div className="chip-luxury border-primary-container/40 bg-input-base text-on-surface">
                        <Sparkles className="w-3 h-3 text-primary-container" />
                        <span>{matchPercent}% Match</span>
                      </div>
                    </div>
                  </div>

                  {/* Bespoke Sensory Tasting Strip */}
                  <div className="mb-4 bg-input-base px-3 py-2 rounded-full border border-tertiary-accent/40 flex items-center justify-between gap-2">
                    <span className="font-label-sm text-[9px] text-secondary-accent">
                      Nuance Fit
                    </span>
                    <div className="tasting-pill-track flex-1 max-w-30">
                      {[1, 2, 3, 4, 5].map((seg) => (
                        <div
                          key={seg}
                          className={`tasting-pill-segment ${seg <= activeSegments ? "active" : ""}`}
                          title={`Aroma Level ${seg}/5`}
                        />
                      ))}
                    </div>
                  </div>

                  {/* Title & Company */}
                  <h3 className="font-headline-sm text-on-surface group-hover:text-primary transition-colors leading-snug">
                    {job.title}
                  </h3>
                  <p className="font-body-sm text-on-surface-variant flex items-center gap-2 mt-2 font-medium">
                    <Building2 className="w-3.5 h-3.5 text-secondary-accent" />
                    <span>{job.company}</span>
                  </p>

                  {/* Meta details */}
                  <div className="flex flex-wrap gap-3.5 font-body-sm text-outline mt-3">
                    <span className="flex items-center gap-1.5">
                      <MapPin className="w-3.5 h-3.5 text-secondary-accent" />
                      <span>{job.location || "Remote"}</span>
                    </span>
                    {job.salary_min && (
                      <span className="flex items-center gap-1.5 text-primary font-medium font-mono">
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
                  <div className="flex flex-wrap gap-1.5 mt-4">
                    {(job.tags || []).slice(0, 4).map((tag) => (
                      <span
                        key={tag}
                        className="chip-luxury text-[9.5px] py-0.5 px-2.5 bg-input-base text-outline border-tertiary-accent/40"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>

                  {/* AI Reasoning Preview */}
                  {job.match_reason && (
                    <p className="font-body-sm text-on-surface-variant/80 mt-4 line-clamp-2 italic bg-input-base p-3.5 rounded-2xl border border-tertiary-accent/30 leading-relaxed">
                      &ldquo;{job.match_reason}&rdquo;
                    </p>
                  )}
                </div>

                {/* Action Buttons */}
                <div className="flex items-center gap-2.5 mt-6 pt-4 border-t border-tertiary-accent/30">
                  <button
                    onClick={() => onAutoApply(job, false)}
                    className="btn-primary flex-1 py-2 text-xs"
                  >
                    <Play className="w-3.5 h-3.5" />
                    <span>
                      {isFreelance ? "Send AI Proposal" : "Auto-Apply"}
                    </span>
                  </button>

                  <button
                    onClick={() => onOpenInterviewPrep(job)}
                    className="btn-secondary py-2 px-3 text-xs"
                    title="View AI Interview & Proposal Prep"
                  >
                    <BookOpen className="w-4 h-4 text-primary" />
                  </button>

                  {job.apply_url && (
                    <a
                      href={job.apply_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="btn-secondary py-2 px-3 text-xs"
                      title="Open Original Job Posting"
                    >
                      <ExternalLink className="w-4 h-4 text-on-surface-variant" />
                    </a>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      ) : (
        <div className="card-luxury p-12 text-center space-y-4">
          <div className="w-14 h-14 rounded-full bg-input-base border border-tertiary-accent/60 flex items-center justify-center mx-auto text-primary-container">
            <Search className="w-6 h-6" />
          </div>
          <h4 className="font-headline-sm text-on-surface">
            No Requisitions Found
          </h4>
          <p className="font-body-sm text-on-surface-variant max-w-md mx-auto leading-relaxed">
            No active positions match your current filter threshold ({minScore}%
            match on {selectedPlatform}). Lower your minimum match score or
            click Ingest Positions above.
          </p>
        </div>
      )}
    </div>
  );
};
