'use client';

import React from 'react';
import { X, BookOpen, MessageSquare, HelpCircle } from 'lucide-react';
import { JobListing, InterviewPrepData, StarStory } from '../types';

interface InterviewModalProps {
  job: JobListing;
  prepData: InterviewPrepData | null;
  onClose: () => void;
}

export const InterviewModal: React.FC<InterviewModalProps> = ({ job, prepData, onClose }) => {
  const isFreelance = job.platform.toLowerCase() === 'upwork';

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 modal-curtain">
      <div className="modal-surface p-7 max-w-2xl w-full max-h-[85vh] flex flex-col justify-between space-y-5">
        {/* Header */}
        <div className="flex items-center justify-between border-b border-tertiary-accent/40 pb-4">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-2xl bg-input-base border border-tertiary-accent/60 text-primary-container">
              <BookOpen className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-headline-sm text-on-surface">
                {isFreelance ? 'Freelance Proposal & Bid Strategy' : 'Interview Prep & STAR Dossier'}
              </h3>
              <p className="font-body-sm text-on-surface-variant">{job.title} at {job.company}</p>
            </div>
          </div>
          <button 
            onClick={onClose} 
            className="p-2 rounded-full text-outline hover:text-on-surface hover:bg-surface-bright transition-all cursor-pointer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Content */}
        <div className="overflow-y-auto terminal-scroll pr-2 space-y-5 font-body-sm text-xs">
          {/* Brief */}
          <div className="bg-input-base border border-tertiary-accent/40 p-5 rounded-2xl">
            <h4 className="font-label-sm font-semibold text-primary-container mb-2 flex items-center gap-2">
              <span className="w-1.5 h-1.5 rounded-full bg-primary" />
              <span>{isFreelance ? 'Client & Project Scope' : 'Company Intelligence'}</span>
            </h4>
            <p className="text-on-surface leading-relaxed">
              {prepData?.company_overview || `${job.company} is hiring for this high-impact position.`}
            </p>
          </div>

          {/* Behavioral Stories or Proposal Hooks */}
          <div>
            <h4 className="font-label-sm font-semibold text-primary-container mb-2.5 flex items-center gap-2">
              <MessageSquare className="w-3.5 h-3.5 text-primary" />
              <span>{isFreelance ? 'Key Value Propositions for Client' : 'Tailored STAR Behavioral Question Templates'}</span>
            </h4>
            <div className="space-y-3">
              {(prepData?.star_stories || []).map((star: StarStory, i: number) => (
                <div key={i} className="bg-input-base border border-tertiary-accent/40 p-4 rounded-2xl space-y-2">
                  <div className="font-medium text-sm text-on-surface">Point: {star.question}</div>
                  <div className="text-on-surface-variant pl-3 border-l-2 border-primary-container/50 space-y-1.5 text-xs">
                    <div><b className="text-primary">Context:</b> {star.situation}</div>
                    <div><b className="text-primary">Action:</b> {star.action}</div>
                    <div><b className="text-primary-container">Result:</b> {star.result}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Questions to Ask */}
          <div>
            <h4 className="font-label-sm font-semibold text-primary-container mb-2.5 flex items-center gap-2">
              <HelpCircle className="w-3.5 h-3.5 text-primary" />
              <span>{isFreelance ? 'Clarification Questions to Hook the Client' : 'Strategic Questions to Ask Hiring Manager'}</span>
            </h4>
            <div className="space-y-2">
              {(prepData?.questions_to_ask_interviewer || []).map((q: string, i: number) => (
                <div key={i} className="bg-input-base border border-tertiary-accent/30 p-3.5 rounded-xl text-on-surface-variant">
                  • {q}
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="pt-4 border-t border-tertiary-accent/30 flex justify-end">
          <button
            onClick={onClose}
            className="btn-secondary py-2 px-6 text-xs"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
};
