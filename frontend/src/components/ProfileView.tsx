"use client";

import React, { useRef, useState } from "react";
import { CandidateProfile, CandidateSkill, CandidateExperience, CandidateEducation } from "../types";
import { API } from "../services/api";
import {
  User,
  Briefcase,
  Award,
  ShieldCheck,
  Save,
  Plus,
  Trash2,
  Globe,
  Link2,
  GraduationCap,
  Upload,
  FileText,
  Pencil,
} from "lucide-react";

interface ProfileViewProps {
  profile: CandidateProfile | null;
  onSaveProfile: (profile: CandidateProfile) => Promise<void> | void;
  onOpenPlatformModal?: () => void;
}

export const ProfileView: React.FC<ProfileViewProps> = ({
  profile,
  onSaveProfile,
  onOpenPlatformModal,
}) => {
  const defaultProfile: CandidateProfile = {
    full_name: "",
    email: "",
    phone: "",
    location: "",
    headline: "",
    summary: "",
    linkedin_url: "",
    github_url: "",
    portfolio_url: "",
    skills: [],
    experience: [],
    education: [],
    target_roles: [],
    preferred_locations: [],
    excluded_companies: [],
    min_salary: 0,
    target_salary: 0,
    salary_currency: "USD",
    workplace_preference: "Remote",
    authorized_to_work: true,
    requires_sponsorship: false,
    notice_period: "",
    daemon_enabled: true,
    auto_apply_review_mode: false,
    min_match_score: 75,
  };

  const [formData, setFormData] = useState<CandidateProfile>(() => {
    if (!profile) return defaultProfile;
    return {
      ...defaultProfile,
      ...profile,
      full_name: profile.full_name ?? "",
      email: profile.email ?? "",
      phone: profile.phone ?? "",
      location: profile.location ?? "",
      headline: profile.headline ?? "",
      summary: profile.summary ?? "",
      linkedin_url: profile.linkedin_url ?? "",
      github_url: profile.github_url ?? "",
      portfolio_url: profile.portfolio_url ?? "",
      skills: profile.skills ?? [],
      experience: profile.experience ?? [],
      education: profile.education ?? [],
      target_roles: profile.target_roles ?? [],
      preferred_locations: profile.preferred_locations ?? [],
      excluded_companies: profile.excluded_companies ?? [],
      min_salary: profile.min_salary ?? 0,
      target_salary: profile.target_salary ?? 0,
      salary_currency: profile.salary_currency ?? "USD",
      workplace_preference: profile.workplace_preference ?? "Remote",
      authorized_to_work: profile.authorized_to_work ?? true,
      requires_sponsorship: profile.requires_sponsorship ?? false,
      notice_period: profile.notice_period ?? "",
      daemon_enabled: profile.daemon_enabled ?? true,
      auto_apply_review_mode: profile.auto_apply_review_mode ?? false,
      min_match_score: profile.min_match_score ?? 75,
      freshness_preference: profile.freshness_preference ?? "3d",
    };
  });
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState<string | null>(null);
  const [parsingResume, setParsingResume] = useState(false);
  const [resumeNotice, setResumeNotice] = useState<string | null>(null);
  const resumeInputRef = useRef<HTMLInputElement>(null);
  const [newSkillName, setNewSkillName] = useState("");
  const [newSkillYears, setNewSkillYears] = useState(3);
  const [showAddSkill, setShowAddSkill] = useState(false);

  const [showAddExp, setShowAddExp] = useState(false);
  const [expCompany, setExpCompany] = useState("");
  const [expRole, setExpRole] = useState("");
  const [expDates, setExpDates] = useState("");
  const [expBullet, setExpBullet] = useState("");
  const [editingExpIdx, setEditingExpIdx] = useState<number | null>(null);
  const [editExpRole, setEditExpRole] = useState("");
  const [editExpCompany, setEditExpCompany] = useState("");
  const [editExpDates, setEditExpDates] = useState("");
  const [editExpBullets, setEditExpBullets] = useState("");

  const [showAddEdu, setShowAddEdu] = useState(false);
  const [eduSchool, setEduSchool] = useState("");
  const [eduDegree, setEduDegree] = useState("");
  const [eduYear, setEduYear] = useState("");
  const [editingEduIdx, setEditingEduIdx] = useState<number | null>(null);
  const [editEduDegree, setEditEduDegree] = useState("");
  const [editEduSchool, setEditEduSchool] = useState("");
  const [editEduYear, setEditEduYear] = useState("");
  const [newRoleInput, setNewRoleInput] = useState("");

  const handleAddTargetRole = () => {
    const val = newRoleInput.trim();
    if (!val) return;
    const existing = formData.target_roles || [];
    if (!existing.includes(val)) {
      setFormData({ ...formData, target_roles: [...existing, val] });
    }
    setNewRoleInput("");
  };

  const handleRemoveTargetRole = (index: number) => {
    setFormData({
      ...formData,
      target_roles: (formData.target_roles || []).filter((_, i) => i !== index),
    });
  };

  const handleResumeUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    setParsingResume(true);
    setSaveError(null);
    setResumeNotice(null);
    try {
      const res = await API.parseResume(file);
      const p = res.parsed || {};
      setFormData((prev) => ({
        ...prev,
        full_name: p.full_name || prev.full_name,
        email: p.email || prev.email,
        phone: p.phone || prev.phone,
        location: p.location || prev.location,
        headline: p.headline || prev.headline,
        summary: p.summary || prev.summary,
        linkedin_url: p.linkedin_url || prev.linkedin_url,
        github_url: p.github_url || prev.github_url,
        portfolio_url: p.portfolio_url || prev.portfolio_url,
        skills: p.skills && p.skills.length > 0 ? p.skills : prev.skills,
        target_roles:
          p.target_roles && p.target_roles.length > 0
            ? p.target_roles
            : prev.target_roles,
        experience:
          p.experience && p.experience.length > 0
            ? p.experience
            : prev.experience,
        education:
          p.education && p.education.length > 0 ? p.education : prev.education,
      }));
      setResumeNotice(
        `Auto-filled from ${res.filename} (${res.chars_extracted} chars). Review your details and click Save Master Profile.`,
      );
    } catch (err) {
      setSaveError(
        err instanceof Error ? err.message : "Failed to parse resume.",
      );
    } finally {
      setParsingResume(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSaveError(null);
    setSavedSuccess(false);
    try {
      const cleaned = { ...formData } as Record<string, unknown>;
      delete cleaned.id;
      delete cleaned.user_id;
      delete cleaned.created_at;
      delete cleaned.updated_at;
      delete cleaned.embedding;
      await onSaveProfile(cleaned as unknown as CandidateProfile);
      setSavedSuccess(true);
      setTimeout(() => setSavedSuccess(false), 3000);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Failed to save Master Profile.");
    } finally {
      setSaving(false);
    }
  };

  const handleAddSkill = () => {
    if (!newSkillName.trim()) return;
    const newSkill: CandidateSkill = {
      name: newSkillName.trim(),
      category: "General",
      years: Number(newSkillYears) || 1,
    };
    setFormData({
      ...formData,
      skills: [...(formData.skills || []), newSkill],
    });
    setNewSkillName("");
    setNewSkillYears(3);
    setShowAddSkill(false);
  };

  const handleRemoveSkill = (index: number) => {
    const updated = (formData.skills || []).filter((_, i) => i !== index);
    setFormData({ ...formData, skills: updated });
  };

  const handleAddExperience = () => {
    if (!expCompany.trim() || !expRole.trim()) return;
    const bullets = expBullet
      .split("\n")
      .map((b) => b.trim())
      .filter(Boolean);
    const entry: CandidateExperience = {
      company: expCompany.trim(),
      role: expRole.trim(),
      dates: expDates.trim() || "Present",
      bullets,
    };
    setFormData({
      ...formData,
      experience: [...(formData.experience || []), entry],
    });
    setExpCompany("");
    setExpRole("");
    setExpDates("");
    setExpBullet("");
    setShowAddExp(false);
  };

  const handleRemoveExperience = (index: number) => {
    setFormData({
      ...formData,
      experience: (formData.experience || []).filter((_, i) => i !== index),
    });
  };

  const handleAddEducation = () => {
    if (!eduSchool.trim() || !eduDegree.trim()) return;
    const entry: CandidateEducation = {
      school: eduSchool.trim(),
      degree: eduDegree.trim(),
      year: eduYear.trim(),
    };
    setFormData({
      ...formData,
      education: [...(formData.education || []), entry],
    });
    setEduSchool("");
    setEduDegree("");
    setEduYear("");
    setShowAddEdu(false);
  };

  const handleRemoveEducation = (index: number) => {
    setFormData({
      ...formData,
      education: (formData.education || []).filter((_, i) => i !== index),
    });
    if (editingEduIdx === index) setEditingEduIdx(null);
  };

  const handleStartEditExp = (idx: number, exp: CandidateExperience) => {
    setEditingExpIdx(idx);
    setEditExpRole(exp.role || "");
    setEditExpCompany(exp.company || "");
    setEditExpDates(exp.dates || "");
    setEditExpBullets((exp.bullets || []).join("\n"));
  };

  const handleSaveEditExp = (idx: number) => {
    if (!editExpRole.trim() && !editExpCompany.trim()) return;
    const bullets = editExpBullets
      .split("\n")
      .map((b) => b.trim())
      .filter(Boolean);
    const updated = [...(formData.experience || [])];
    updated[idx] = {
      role: editExpRole.trim(),
      company: editExpCompany.trim(),
      dates: editExpDates.trim(),
      bullets,
    };
    setFormData({ ...formData, experience: updated });
    setEditingExpIdx(null);
  };

  const handleStartEditEdu = (idx: number, edu: CandidateEducation) => {
    setEditingEduIdx(idx);
    setEditEduDegree(edu.degree || "");
    setEditEduSchool(edu.school || "");
    setEditEduYear(edu.year || "");
  };

  const handleSaveEditEdu = (idx: number) => {
    if (!editEduDegree.trim() && !editEduSchool.trim()) return;
    const updated = [...(formData.education || [])];
    updated[idx] = {
      degree: editEduDegree.trim(),
      school: editEduSchool.trim(),
      year: editEduYear.trim(),
    };
    setFormData({ ...formData, education: updated });
    setEditingEduIdx(null);
  };

  const isNewProfile = !profile || !profile.full_name;

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      {/* Top Banner - Espresso Velvet Luxury Card */}
      <div className="card-luxury p-8 flex flex-wrap items-center justify-between gap-5">
        <div className="flex items-center gap-4">
          <div className="w-16 h-16 rounded-full bg-linear-to-tr from-tertiary-accent via-secondary-accent to-primary-container border border-primary/30 flex items-center justify-center text-neutral-dark font-display font-bold text-2xl shadow-lg shadow-surface-container-lowest/80">
            {formData.full_name?.charAt(0)?.toUpperCase() || (
              <User className="w-7 h-7" />
            )}
          </div>
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="font-headline-md text-on-surface">
                {formData.full_name || "Master Candidate Profile"}
              </h2>
              {isNewProfile && (
                <span className="chip-luxury text-primary border-primary-container/40">
                  Needs Setup
                </span>
              )}
            </div>
            <p className="font-body-sm text-on-surface-variant mt-1">
              {formData.headline ||
                "Configure your master dossier once. The autonomous engine references ground truth to solve arbitrary questions & tailor ATS CVs."}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <input
            ref={resumeInputRef}
            type="file"
            accept=".pdf,.docx,.txt,.md"
            onChange={(e) => void handleResumeUpload(e)}
            className="hidden"
          />
          <button
            type="button"
            disabled={parsingResume}
            onClick={() => resumeInputRef.current?.click()}
            className="btn-secondary border-primary/40 text-primary disabled:opacity-60"
            title="Upload PDF, DOCX, or TXT resume to auto-fill Master Profile"
          >
            <Upload className={`w-4 h-4 ${parsingResume ? "animate-bounce" : ""}`} />
            <span>{parsingResume ? "Parsing Resume..." : "Auto-Fill from Resume"}</span>
          </button>

          {onOpenPlatformModal && (
            <button
              type="button"
              onClick={onOpenPlatformModal}
              className="btn-secondary"
            >
              <Globe className="w-4 h-4 text-primary" />
              <span>Connect Portals</span>
            </button>
          )}

          <button type="submit" disabled={saving} className="btn-primary disabled:opacity-60">
            <Save className="w-4 h-4" />
            <span>
              {saving
                ? "Saving..."
                : savedSuccess
                  ? "Saved to Vector DB!"
                  : "Save Master Profile"}
            </span>
          </button>
        </div>
      </div>

      {resumeNotice && (
        <div className="p-3.5 rounded-xl bg-secondary/10 border border-secondary/35 text-xs text-secondary flex items-center gap-2">
          <FileText className="w-4 h-4 shrink-0" />
          <span>{resumeNotice}</span>
        </div>
      )}

      {saveError && (
        <div className="p-3.5 rounded-xl bg-error-container/30 border border-error/40 text-xs text-error">
          {saveError}
        </div>
      )}

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Left Column: Personal Info, Links & Directives */}
        <div className="space-y-6">
          {/* Contact Details */}
          <div className="card-luxury p-6 space-y-4">
            <h3 className="font-headline-sm text-on-surface flex items-center gap-2 border-b border-tertiary-accent/40 pb-3">
              <User className="w-4 h-4 text-primary-container" />
              <span>Contact Information</span>
            </h3>

            <div>
              <label className="font-label-sm text-outline">Full Name</label>
              <input
                type="text"
                required
                placeholder="e.g. Alex Mercer"
                value={formData.full_name ?? ""}
                onChange={(e) =>
                  setFormData({ ...formData, full_name: e.target.value })
                }
                className="w-full input-luxury mt-1.5"
              />
            </div>

            <div>
              <label className="font-label-sm text-outline">
                Email Address
              </label>
              <input
                type="email"
                required
                placeholder="alex.mercer@gmail.com"
                value={formData.email ?? ""}
                onChange={(e) =>
                  setFormData({ ...formData, email: e.target.value })
                }
                className="w-full input-luxury mt-1.5"
              />
            </div>

            <div>
              <label className="font-label-sm text-outline">Phone</label>
              <input
                type="text"
                placeholder="+1 (555) 234-5678"
                value={formData.phone ?? ""}
                onChange={(e) =>
                  setFormData({ ...formData, phone: e.target.value })
                }
                className="w-full input-luxury mt-1.5"
              />
            </div>

            <div>
              <label className="font-label-sm text-outline">
                Location / City
              </label>
              <input
                type="text"
                placeholder="San Francisco, CA (Remote)"
                value={formData.location ?? ""}
                onChange={(e) =>
                  setFormData({ ...formData, location: e.target.value })
                }
                className="w-full input-luxury mt-1.5"
              />
            </div>
          </div>

          {/* Social Profiles & Portfolio */}
          <div className="card-luxury p-6 space-y-4">
            <h3 className="font-headline-sm text-on-surface flex items-center gap-2 border-b border-tertiary-accent/40 pb-3">
              <Link2 className="w-4 h-4 text-primary-container" />
              <span>Links & Portals</span>
            </h3>

            <div>
              <label className="font-label-sm text-outline">
                LinkedIn Profile URL
              </label>
              <input
                type="url"
                placeholder="https://linkedin.com/in/username"
                value={formData.linkedin_url || ""}
                onChange={(e) =>
                  setFormData({ ...formData, linkedin_url: e.target.value })
                }
                className="w-full input-luxury mt-1.5 font-mono text-xs"
              />
            </div>

            <div>
              <label className="font-label-sm text-outline">
                GitHub / Portfolio URL
              </label>
              <input
                type="url"
                placeholder="https://github.com/username"
                value={formData.github_url || ""}
                onChange={(e) =>
                  setFormData({ ...formData, github_url: e.target.value })
                }
                className="w-full input-luxury mt-1.5 font-mono text-xs"
              />
            </div>
          </div>

          {/* Legal & Preferences */}
          <div className="card-luxury p-6 space-y-4">
            <h3 className="font-headline-sm text-on-surface flex items-center gap-2 border-b border-tertiary-accent/40 pb-3">
              <ShieldCheck className="w-4 h-4 text-primary" />
              <span>Work Directives</span>
            </h3>

            <div className="flex items-center justify-between font-body-sm py-1.5">
              <span className="text-on-surface-variant">
                Authorized to Work in Target Region
              </span>
              <input
                type="checkbox"
                checked={formData.authorized_to_work}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    authorized_to_work: e.target.checked,
                  })
                }
                className="checkbox-luxury"
              />
            </div>

            <div className="flex items-center justify-between font-body-sm py-1.5">
              <span className="text-on-surface-variant">
                Requires Visa Sponsorship
              </span>
              <input
                type="checkbox"
                checked={formData.requires_sponsorship}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    requires_sponsorship: e.target.checked,
                  })
                }
                className="checkbox-luxury"
              />
            </div>

            <div>
              <label className="font-label-sm text-outline">
                Workplace Preference
              </label>
              <select
                value={formData.workplace_preference ?? "Remote"}
                onChange={(e) =>
                  setFormData({
                    ...formData,
                    workplace_preference: e.target.value as
                      | "Remote"
                      | "Hybrid"
                      | "On-site",
                  })
                }
                className="w-full input-luxury mt-1.5 cursor-pointer"
              >
                <option value="Remote">Remote</option>
                <option value="Hybrid">Hybrid</option>
                <option value="On-site">On-site</option>
              </select>
            </div>

            <div>
              <label className="font-label-sm text-outline">
                Target Compensation
              </label>
              <div className="flex items-center gap-2 mt-1.5">
                <input
                  type="number"
                  value={formData.target_salary ?? 0}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      target_salary: Number(e.target.value),
                    })
                  }
                  className="w-full input-luxury font-mono text-xs"
                />
                <span className="font-label-sm text-outline">
                  {formData.salary_currency}
                </span>
              </div>
            </div>

            <div>
              <label className="font-label-sm text-outline">
                Notice Period / Availability
              </label>
              <input
                type="text"
                placeholder="Immediate / 2 Weeks"
                value={formData.notice_period ?? ""}
                onChange={(e) =>
                  setFormData({ ...formData, notice_period: e.target.value })
                }
                className="w-full input-luxury mt-1.5"
              />
            </div>

            <div className="pt-3 border-t border-white/10 space-y-3">
              <div className="flex items-center justify-between font-body-sm">
                <span className="text-on-surface-variant">
                  Enable 24/7 Preference Scraping
                </span>
                <input
                  type="checkbox"
                  checked={formData.daemon_enabled ?? true}
                  onChange={(e) =>
                    setFormData({ ...formData, daemon_enabled: e.target.checked })
                  }
                  className="checkbox-luxury"
                />
              </div>

              <div>
                <label className="font-label-sm text-outline">
                  24/7 Min Match Score ({formData.min_match_score ?? 75}%)
                </label>
                <input
                  type="range"
                  min={50}
                  max={95}
                  step={5}
                  value={formData.min_match_score ?? 75}
                  onChange={(e) =>
                    setFormData({ ...formData, min_match_score: Number(e.target.value) })
                  }
                  className="w-full accent-[#e39364] mt-1 cursor-pointer"
                />
              </div>

              <div>
                <label className="font-label-sm text-outline">
                  Default Job Freshness (Scrape Filter)
                </label>
                <select
                  value={formData.freshness_preference || "3d"}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      freshness_preference: e.target.value as CandidateProfile["freshness_preference"],
                    })
                  }
                  className="w-full input-luxury mt-1.5 text-xs"
                >
                  <option value="24h">Past 24 Hours (Ultra Fresh)</option>
                  <option value="3d">Past 3 Days (Recommended)</option>
                  <option value="7d">Past 7 Days</option>
                  <option value="14d">Past 14 Days</option>
                  <option value="any">Any Time</option>
                </select>
              </div>

              <div>
                <label className="font-label-sm text-outline">
                  Preferred Locations (comma-separated)
                </label>
                <input
                  type="text"
                  placeholder="Remote, Bangalore, New York"
                  value={(formData.preferred_locations || []).join(", ")}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      preferred_locations: e.target.value
                        .split(",")
                        .map((s) => s.trim())
                        .filter(Boolean),
                    })
                  }
                  className="w-full input-luxury mt-1.5 text-xs"
                />
              </div>

              <div>
                <label className="font-label-sm text-outline">
                  Excluded Companies (comma-separated)
                </label>
                <input
                  type="text"
                  placeholder="Skip specific companies..."
                  value={(formData.excluded_companies || []).join(", ")}
                  onChange={(e) =>
                    setFormData({
                      ...formData,
                      excluded_companies: e.target.value
                        .split(",")
                        .map((s) => s.trim())
                        .filter(Boolean),
                    })
                  }
                  className="w-full input-luxury mt-1.5 text-xs"
                />
              </div>
            </div>
          </div>
        </div>

        {/* Right Columns: Headline, Summary & Interactive Skills Matrix */}
        <div className="lg:col-span-2 space-y-6">
          {/* Professional Summary */}
          <div className="card-luxury p-6 space-y-4">
            <h3 className="font-headline-sm text-on-surface flex items-center gap-2 border-b border-tertiary-accent/40 pb-3">
              <Briefcase className="w-4 h-4 text-primary-container" />
              <span>Professional Headline & Value Proposition</span>
            </h3>

            <div>
              <label className="font-label-sm text-outline">
                Headline / Target Role
              </label>
              <input
                type="text"
                placeholder="Senior Full Stack & AI Systems Engineer"
                value={formData.headline ?? ""}
                onChange={(e) =>
                  setFormData({ ...formData, headline: e.target.value })
                }
                className="w-full input-luxury mt-1.5 font-medium"
              />
            </div>

            <div>
              <label className="font-label-sm text-outline">
                Executive Bio & Career Summary (Vector Embeddings Ground Truth)
              </label>
              <textarea
                rows={5}
                placeholder="Describe your background, core architectures, tech stack, and proudest engineering accomplishments..."
                value={formData.summary ?? ""}
                onChange={(e) =>
                  setFormData({ ...formData, summary: e.target.value })
                }
                className="w-full input-luxury-rounded mt-1.5 leading-relaxed"
              />
            </div>

            <div>
              <label className="font-label-sm text-outline">
                Target Roles (Drives 24/7 Automated Job Scraping)
              </label>
              <div className="flex items-center gap-2 mt-1.5">
                <input
                  type="text"
                  placeholder="e.g. Backend Engineer, Python Developer, Full Stack AI"
                  value={newRoleInput}
                  onChange={(e) => setNewRoleInput(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      handleAddTargetRole();
                    }
                  }}
                  className="flex-1 input-luxury text-xs"
                />
                <button
                  type="button"
                  onClick={handleAddTargetRole}
                  className="btn-secondary py-2 px-3.5 text-xs"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Add Role</span>
                </button>
              </div>
              <div className="flex flex-wrap gap-2 mt-2.5">
                {(formData.target_roles || []).map((role, idx) => (
                  <span
                    key={idx}
                    className="chip-luxury text-xs py-1 px-3 bg-input-base border-primary-container/40 text-on-surface flex items-center gap-1.5"
                  >
                    <span>{role}</span>
                    <button
                      type="button"
                      onClick={() => handleRemoveTargetRole(idx)}
                      className="text-outline hover:text-error cursor-pointer"
                    >
                      &times;
                    </button>
                  </span>
                ))}
              </div>
            </div>
          </div>

          {/* Skills Matrix */}
          <div className="card-luxury p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-tertiary-accent/40 pb-3">
              <h3 className="font-headline-sm text-on-surface flex items-center gap-2">
                <Award className="w-4 h-4 text-primary" />
                <span>Skills Matrix & Tenure</span>
              </h3>
              <button
                type="button"
                onClick={() => setShowAddSkill(!showAddSkill)}
                className="btn-secondary py-1.5 px-3 text-xs"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Add Skill</span>
              </button>
            </div>

            {/* Add Skill Form */}
            {showAddSkill && (
              <div className="bg-input-base p-4 rounded-2xl border border-primary-container/40 flex flex-wrap items-center gap-3">
                <input
                  type="text"
                  placeholder="Skill name (e.g. Python, React, PostgreSQL)"
                  value={newSkillName}
                  onChange={(e) => setNewSkillName(e.target.value)}
                  className="flex-1 input-luxury"
                />
                <div className="flex items-center gap-1.5">
                  <span className="font-label-sm text-outline">Exp:</span>
                  <input
                    type="number"
                    min="1"
                    max="30"
                    value={newSkillYears}
                    onChange={(e) => setNewSkillYears(Number(e.target.value))}
                    className="w-16 input-luxury text-center font-mono"
                  />
                  <span className="font-label-sm text-outline">yrs</span>
                </div>
                <button
                  type="button"
                  onClick={handleAddSkill}
                  className="btn-primary py-2 px-4 text-xs"
                >
                  Confirm
                </button>
              </div>
            )}

            {/* Skills Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-3">
              {(formData.skills || []).map((skill, index) => (
                <div
                  key={index}
                  className="bg-input-base border border-tertiary-accent/40 p-3.5 rounded-2xl flex items-center justify-between group hover:border-primary-container/50 transition-all"
                >
                  <div>
                    <div className="font-semibold font-body-sm text-on-surface">
                      {skill.name}
                    </div>
                    <div className="font-label-sm text-outline mt-0.5">
                      {skill.years} yrs exp
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => handleRemoveSkill(index)}
                    className="opacity-0 group-hover:opacity-100 p-1 text-outline hover:text-error transition-all cursor-pointer"
                    title="Remove skill"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
              {(!formData.skills || formData.skills.length === 0) && (
                <div className="col-span-full py-8 text-center font-body-sm text-outline italic">
                  No skills added yet. Click &ldquo;+ Add Skill&rdquo; above to
                  specify technical proficiencies used for ATS vector matching.
                </div>
              )}
            </div>
          </div>

          {/* Work Experience */}
          <div className="card-luxury p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-tertiary-accent/40 pb-3">
              <h3 className="font-headline-sm text-on-surface flex items-center gap-2">
                <Briefcase className="w-4 h-4 text-primary-container" />
                <span>Work Experience (Used in Resume PDF &amp; STAR Prep)</span>
              </h3>
              <button
                type="button"
                onClick={() => setShowAddExp(!showAddExp)}
                className="btn-secondary py-1.5 px-3 text-xs"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Add Role</span>
              </button>
            </div>

            {showAddExp && (
              <div className="bg-input-base p-4 rounded-2xl border border-primary-container/40 space-y-3">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                  <input
                    type="text"
                    placeholder="Role / Title"
                    value={expRole}
                    onChange={(e) => setExpRole(e.target.value)}
                    className="input-luxury text-xs"
                  />
                  <input
                    type="text"
                    placeholder="Company"
                    value={expCompany}
                    onChange={(e) => setExpCompany(e.target.value)}
                    className="input-luxury text-xs"
                  />
                  <input
                    type="text"
                    placeholder="Dates (e.g. 2022 - Present)"
                    value={expDates}
                    onChange={(e) => setExpDates(e.target.value)}
                    className="input-luxury text-xs"
                  />
                </div>
                <textarea
                  rows={3}
                  placeholder="Key achievements (one bullet per line)..."
                  value={expBullet}
                  onChange={(e) => setExpBullet(e.target.value)}
                  className="w-full input-luxury-rounded text-xs"
                />
                <div className="flex justify-end">
                  <button
                    type="button"
                    onClick={handleAddExperience}
                    className="btn-primary py-1.5 px-4 text-xs"
                  >
                    Add Experience
                  </button>
                </div>
              </div>
            )}

            <div className="space-y-3">
              {(formData.experience || []).map((exp, idx) => (
                <div
                  key={idx}
                  className="bg-input-base border border-tertiary-accent/40 p-4 rounded-2xl group"
                >
                  {editingExpIdx === idx ? (
                    <div className="space-y-3">
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                        <input
                          type="text"
                          placeholder="Role / Title"
                          value={editExpRole}
                          onChange={(e) => setEditExpRole(e.target.value)}
                          className="input-luxury text-xs"
                        />
                        <input
                          type="text"
                          placeholder="Company"
                          value={editExpCompany}
                          onChange={(e) => setEditExpCompany(e.target.value)}
                          className="input-luxury text-xs"
                        />
                        <input
                          type="text"
                          placeholder="Dates (e.g. 2022 - Present)"
                          value={editExpDates}
                          onChange={(e) => setEditExpDates(e.target.value)}
                          className="input-luxury text-xs"
                        />
                      </div>
                      <textarea
                        rows={3}
                        placeholder="Key achievements (one bullet per line)..."
                        value={editExpBullets}
                        onChange={(e) => setEditExpBullets(e.target.value)}
                        className="w-full input-luxury-rounded text-xs"
                      />
                      <div className="flex justify-end gap-2">
                        <button
                          type="button"
                          onClick={() => setEditingExpIdx(null)}
                          className="btn-secondary py-1.5 px-3 text-xs"
                        >
                          Cancel
                        </button>
                        <button
                          type="button"
                          onClick={() => handleSaveEditExp(idx)}
                          className="btn-primary py-1.5 px-4 text-xs"
                        >
                          Save Role
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <div className="font-semibold text-sm text-on-surface">
                          {exp.role}{" "}
                          {exp.company && (
                            <span className="text-primary-container">
                              @{exp.company}
                            </span>
                          )}
                        </div>
                        <div className="font-label-sm text-outline mt-0.5">
                          {exp.dates}
                        </div>
                        {exp.bullets?.length > 0 && (
                          <ul className="mt-2 space-y-1 text-xs text-on-surface-variant list-disc list-inside">
                            {exp.bullets.map((b, bi) => (
                              <li key={bi}>{b}</li>
                            ))}
                          </ul>
                        )}
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          type="button"
                          onClick={() => handleStartEditExp(idx, exp)}
                          className="p-1.5 rounded-lg text-outline hover:text-primary hover:bg-white/5 transition-all cursor-pointer"
                          title="Edit experience"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleRemoveExperience(idx)}
                          className="p-1.5 rounded-lg text-outline hover:text-error hover:bg-white/5 transition-all cursor-pointer"
                          title="Remove experience"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
              {(!formData.experience || formData.experience.length === 0) && (
                <div className="py-4 text-center font-body-sm text-outline italic text-xs">
                  No work experience added yet. Add roles above to populate your tailored ATS resume PDFs.
                </div>
              )}
            </div>
          </div>

          {/* Education */}
          <div className="card-luxury p-6 space-y-4">
            <div className="flex items-center justify-between border-b border-tertiary-accent/40 pb-3">
              <h3 className="font-headline-sm text-on-surface flex items-center gap-2">
                <GraduationCap className="w-4 h-4 text-primary" />
                <span>Education</span>
              </h3>
              <button
                type="button"
                onClick={() => setShowAddEdu(!showAddEdu)}
                className="btn-secondary py-1.5 px-3 text-xs"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Add Education</span>
              </button>
            </div>

            {showAddEdu && (
              <div className="bg-input-base p-4 rounded-2xl border border-primary-container/40 grid grid-cols-1 sm:grid-cols-4 gap-3 items-center">
                <input
                  type="text"
                  placeholder="Degree (e.g. B.S. Computer Science)"
                  value={eduDegree}
                  onChange={(e) => setEduDegree(e.target.value)}
                  className="sm:col-span-2 input-luxury text-xs"
                />
                <input
                  type="text"
                  placeholder="School / University"
                  value={eduSchool}
                  onChange={(e) => setEduSchool(e.target.value)}
                  className="input-luxury text-xs"
                />
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    placeholder="Year"
                    value={eduYear}
                    onChange={(e) => setEduYear(e.target.value)}
                    className="w-full input-luxury text-xs font-mono"
                  />
                  <button
                    type="button"
                    onClick={handleAddEducation}
                    className="btn-primary py-2 px-3 text-xs whitespace-nowrap"
                  >
                    Add
                  </button>
                </div>
              </div>
            )}

            <div className="space-y-2.5">
              {(formData.education || []).map((edu, idx) => (
                <div
                  key={idx}
                  className="bg-input-base border border-tertiary-accent/40 p-3.5 rounded-2xl group"
                >
                  {editingEduIdx === idx ? (
                    <div className="grid grid-cols-1 sm:grid-cols-4 gap-2.5 items-center">
                      <input
                        type="text"
                        placeholder="Degree"
                        value={editEduDegree}
                        onChange={(e) => setEditEduDegree(e.target.value)}
                        className="sm:col-span-2 input-luxury text-xs"
                      />
                      <input
                        type="text"
                        placeholder="School / University"
                        value={editEduSchool}
                        onChange={(e) => setEditEduSchool(e.target.value)}
                        className="input-luxury text-xs"
                      />
                      <div className="flex items-center gap-1.5">
                        <input
                          type="text"
                          placeholder="Year"
                          value={editEduYear}
                          onChange={(e) => setEditEduYear(e.target.value)}
                          className="w-full input-luxury text-xs font-mono"
                        />
                        <button
                          type="button"
                          onClick={() => handleSaveEditEdu(idx)}
                          className="btn-primary py-1.5 px-2.5 text-xs"
                        >
                          Save
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingEduIdx(null)}
                          className="btn-secondary py-1.5 px-2.5 text-xs"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <div className="font-semibold text-xs text-on-surface">{edu.degree}</div>
                        <div className="text-xs text-outline">{edu.school} {edu.year ? `(${edu.year})` : ""}</div>
                      </div>
                      <div className="flex items-center gap-1 shrink-0">
                        <button
                          type="button"
                          onClick={() => handleStartEditEdu(idx, edu)}
                          className="p-1.5 rounded-lg text-outline hover:text-primary hover:bg-white/5 transition-all cursor-pointer"
                          title="Edit education"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                        </button>
                        <button
                          type="button"
                          onClick={() => handleRemoveEducation(idx)}
                          className="p-1.5 rounded-lg text-outline hover:text-error hover:bg-white/5 transition-all cursor-pointer"
                          title="Remove education"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </form>
  );
};
