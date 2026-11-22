"use client";

import React, { useState } from "react";
import { CandidateProfile, CandidateSkill } from "../types";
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
} from "lucide-react";

interface ProfileViewProps {
  profile: CandidateProfile | null;
  onSaveProfile: (profile: CandidateProfile) => void;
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
    min_salary: 100000,
    target_salary: 140000,
    salary_currency: "USD",
    workplace_preference: "Remote",
    authorized_to_work: true,
    requires_sponsorship: false,
    notice_period: "Immediate / 2 Weeks",
  };

  const [formData, setFormData] = useState<CandidateProfile>(
    profile || defaultProfile,
  );
  const [savedSuccess, setSavedSuccess] = useState(false);
  const [newSkillName, setNewSkillName] = useState("");
  const [newSkillYears, setNewSkillYears] = useState(3);
  const [showAddSkill, setShowAddSkill] = useState(false);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSaveProfile(formData);
    setSavedSuccess(true);
    setTimeout(() => setSavedSuccess(false), 3000);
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

        <div className="flex items-center gap-3">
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

          <button type="submit" className="btn-primary">
            <Save className="w-4 h-4" />
            <span>
              {savedSuccess ? "Saved to Vector DB!" : "Save Master Profile"}
            </span>
          </button>
        </div>
      </div>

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
                value={formData.full_name}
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
                value={formData.email}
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
                value={formData.phone}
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
                value={formData.location}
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
                value={formData.workplace_preference}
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
                  value={formData.target_salary}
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
                value={formData.notice_period}
                onChange={(e) =>
                  setFormData({ ...formData, notice_period: e.target.value })
                }
                className="w-full input-luxury mt-1.5"
              />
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
                value={formData.headline}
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
                value={formData.summary}
                onChange={(e) =>
                  setFormData({ ...formData, summary: e.target.value })
                }
                className="w-full input-luxury-rounded mt-1.5 leading-relaxed"
              />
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
        </div>
      </div>
    </form>
  );
};
