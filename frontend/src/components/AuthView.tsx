"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Lock,
  Mail,
  User as UserIcon,
  Sparkles,
  ShieldCheck,
  Layers,
  RefreshCw,
  KeyRound,
  ArrowLeft,
} from "lucide-react";
import { Logo } from "./Logo";
import { API, ApiError } from "../services/api";
import { AuthUser } from "../types";

interface AuthViewProps {
  onAuthenticated: (user: AuthUser) => void;
}

declare global {
  interface Window {
    turnstile?: {
      render: (
        el: HTMLElement,
        opts: { sitekey: string; theme?: "dark" | "light"; callback: (token: string) => void },
      ) => string;
      reset: (widgetId?: string) => void;
    };
  }
}

export const AuthView: React.FC<AuthViewProps> = ({ onAuthenticated }) => {
  const [mode, setMode] = useState<"login" | "register" | "verify-otp">("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [otpNotice, setOtpNotice] = useState<string | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [turnstileSiteKey, setTurnstileSiteKey] = useState<string | null>(null);
  const [turnstileToken, setTurnstileToken] = useState<string>("");
  const turnstileContainerRef = useRef<HTMLDivElement>(null);
  const turnstileWidgetRef = useRef<string | undefined>(undefined);

  useEffect(() => {
    let ignore = false;
    async function loadAuthConfig() {
      try {
        const cfg = await API.getAuthConfig();
        if (!ignore && cfg.turnstile_site_key) {
          setTurnstileSiteKey(cfg.turnstile_site_key);
        }
      } catch {
        // Ignore auth config fetch failure
      }
    }
    void loadAuthConfig();
    return () => {
      ignore = true;
    };
  }, []);

  useEffect(() => {
    if (!turnstileSiteKey || mode === "login") return;
    let mounted = true;
    const renderWidget = () => {
      if (!mounted || !turnstileContainerRef.current || !window.turnstile) return;
      turnstileContainerRef.current.innerHTML = "";
      turnstileWidgetRef.current = window.turnstile.render(turnstileContainerRef.current, {
        sitekey: turnstileSiteKey,
        theme: "dark",
        callback: (token: string) => setTurnstileToken(token),
      });
    };
    if (window.turnstile) {
      renderWidget();
      return () => {
        mounted = false;
      };
    }
    const script = document.createElement("script");
    script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
    script.async = true;
    script.defer = true;
    script.onload = renderWidget;
    document.head.appendChild(script);
    return () => {
      mounted = false;
    };
  }, [turnstileSiteKey, mode]);

  useEffect(() => {
    if (resendCooldown <= 0) return;
    const timer = window.setInterval(() => {
      setResendCooldown((prev) => (prev <= 1 ? 0 : prev - 1));
    }, 1000);
    return () => window.clearInterval(timer);
  }, [resendCooldown]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (mode === "register") {
        const res = await API.register({
          email,
          password,
          full_name: fullName,
          turnstile_token: turnstileToken || undefined,
        });
        setEmail(res.email);
        setOtpCode("");
        setOtpNotice(res.message);
        setResendCooldown(30);
        setMode("verify-otp");
        return;
      }

      if (mode === "verify-otp") {
        const res = await API.verifyOtp({ email, otp: otpCode.trim() });
        onAuthenticated(res.user);
        return;
      }

      const res = await API.login({ email, password });
      onAuthenticated(res.user);
    } catch (err) {
      if (err instanceof ApiError && err.requiresVerification) {
        setEmail(err.email || email);
        setOtpCode("");
        setOtpNotice(err.message);
        setResendCooldown(30);
        setMode("verify-otp");
        setError(null);
      } else {
        setError(err instanceof Error ? err.message : "Authentication failed.");
        if (window.turnstile && turnstileWidgetRef.current) {
          window.turnstile.reset(turnstileWidgetRef.current);
          setTurnstileToken("");
        }
      }
    } finally {
      setLoading(false);
    }
  };

  const handleResendOtp = async () => {
    if (resendCooldown > 0) return;
    setError(null);
    setLoading(true);
    try {
      const res = await API.resendOtp({
        email,
        turnstile_token: turnstileToken || undefined,
      });
      if (res.already_verified) {
        setMode("login");
        setOtpNotice(res.message);
      } else {
        setOtpNotice(res.message);
        setResendCooldown(30);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not resend OTP.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-surface text-on-surface flex items-center justify-center p-4 sm:p-8">
      <div className="w-full max-w-4xl grid grid-cols-1 lg:grid-cols-2 gap-6 items-stretch">
        {/* Left: SaaS Value Prop */}
        <div className="card-luxury p-8 flex flex-col justify-between space-y-6">
          <div className="space-y-5">
            <Logo size="lg" />
            <div>
              <h1 className="font-headline-lg text-on-surface">
                Autonomous Multi-Portal Job Engine
              </h1>
              <p className="font-body-sm text-on-surface-variant mt-2 leading-relaxed">
                Create your Master Profile once. HuntFlow verifies real accounts via Resend Email OTP, searches live ATS &amp; job feeds tailored to your preferences, and syncs unlocked portals 24/7.
              </p>
            </div>
          </div>

          <div className="space-y-3 pt-4 border-t border-white/10 text-xs text-on-surface-variant">
            <div className="flex items-start gap-2.5">
              <Layers className="w-4 h-4 text-primary shrink-0 mt-0.5" />
              <span>
                <strong className="text-on-surface">Dynamic Portal Catalog:</strong> Feature-flagged portal access across Free, Pro, and Enterprise tiers.
              </span>
            </div>
            <div className="flex items-start gap-2.5">
              <Sparkles className="w-4 h-4 text-secondary shrink-0 mt-0.5" />
              <span>
                <strong className="text-on-surface">24/7 Per-User Scraping:</strong> Vector ranking tailored strictly to your skills, target roles, salary, and remote rules.
              </span>
            </div>
            <div className="flex items-start gap-2.5">
              <RefreshCw className="w-4 h-4 text-tertiary shrink-0 mt-0.5" />
              <span>
                <strong className="text-on-surface">Resend OTP + Bot Guard:</strong> Rate limiting, disposable-email blocking, and email verification gate every workspace.
              </span>
            </div>
          </div>
        </div>

        {/* Right: Sign In / Create Account / Verify OTP Card */}
        <div className="card-luxury p-8 flex flex-col justify-center space-y-6">
          {mode !== "verify-otp" ? (
            <div className="flex items-center gap-1 bg-surface-container-low p-1 rounded-xl border border-white/10">
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                  setOtpNotice(null);
                }}
                className={`flex-1 py-2 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                  mode === "login"
                    ? "bg-primary-container/20 text-primary border border-primary/40"
                    : "text-on-surface-variant hover:text-on-surface"
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode("register");
                  setError(null);
                  setOtpNotice(null);
                }}
                className={`flex-1 py-2 text-xs font-semibold rounded-lg transition-all cursor-pointer ${
                  mode === "register"
                    ? "bg-primary-container/20 text-primary border border-primary/40"
                    : "text-on-surface-variant hover:text-on-surface"
                }`}
              >
                Create Account
              </button>
            </div>
          ) : (
            <div className="flex items-center justify-between border-b border-white/10 pb-3">
              <div className="flex items-center gap-2">
                <KeyRound className="w-4 h-4 text-primary" />
                <span className="font-headline-sm text-on-surface">Verify Email OTP</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setMode("login");
                  setError(null);
                }}
                className="text-xs text-outline hover:text-on-surface inline-flex items-center gap-1 cursor-pointer"
              >
                <ArrowLeft className="w-3.5 h-3.5" />
                <span>Back</span>
              </button>
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            {mode === "register" && (
              <div>
                <label className="text-xs font-medium text-outline block mb-1.5">
                  Full Name
                </label>
                <div className="relative">
                  <UserIcon className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                  <input
                    type="text"
                    required
                    autoComplete="name"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Taylor"
                    className="w-full input-luxury pl-11"
                  />
                </div>
              </div>
            )}

            {mode !== "verify-otp" ? (
              <>
                <div>
                  <label className="text-xs font-medium text-outline block mb-1.5">
                    Work Email
                  </label>
                  <div className="relative">
                    <Mail className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                    <input
                      type="email"
                      required
                      autoComplete="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@domain.com"
                      className="w-full input-luxury pl-11"
                    />
                  </div>
                </div>

                <div>
                  <label className="text-xs font-medium text-outline block mb-1.5">
                    Password
                  </label>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                    <input
                      type="password"
                      required
                      minLength={6}
                      autoComplete={mode === "register" ? "new-password" : "current-password"}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="Minimum 6 characters"
                      className="w-full input-luxury pl-11"
                    />
                  </div>
                </div>
              </>
            ) : (
              <>
                {otpNotice && (
                  <div className="p-3 rounded-xl bg-primary-container/10 border border-primary/30 text-xs text-primary leading-relaxed">
                    {otpNotice}
                  </div>
                )}

                <div>
                  <label className="text-xs font-medium text-outline block mb-1.5">
                    6-Digit Verification Code for <strong className="text-on-surface">{email}</strong>
                  </label>
                  <input
                    type="text"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    pattern="[0-9]{6}"
                    maxLength={6}
                    required
                    value={otpCode}
                    onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                    placeholder="123456"
                    className="w-full input-luxury text-center font-mono text-2xl tracking-[0.45em] py-3"
                  />
                </div>
              </>
            )}

            {turnstileSiteKey && mode !== "login" && (
              <div ref={turnstileContainerRef} className="pt-1 flex justify-center" />
            )}

            {error && (
              <div className="p-3 rounded-xl bg-error-container/30 border border-error/40 text-xs text-error">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading || (mode === "verify-otp" && otpCode.length !== 6)}
              className="btn-primary w-full py-2.5"
            >
              <ShieldCheck className="w-4 h-4" />
              <span>
                {loading
                  ? "Verifying..."
                  : mode === "verify-otp"
                    ? "Verify Code & Enter Workspace"
                    : mode === "register"
                      ? "Send Verification Code"
                      : "Sign In to Workspace"}
              </span>
            </button>

            {mode === "verify-otp" && (
              <button
                type="button"
                disabled={resendCooldown > 0 || loading}
                onClick={() => void handleResendOtp()}
                className="btn-secondary w-full py-2 text-xs"
              >
                <RefreshCw className="w-3.5 h-3.5" />
                <span>
                  {resendCooldown > 0
                    ? `Resend OTP in ${resendCooldown}s`
                    : "Resend 6-Digit Code"}
                </span>
              </button>
            )}

            <p className="text-[11px] text-outline text-center leading-relaxed">
              The very first verified account becomes Workspace Admin to manage dynamic portals, plans, and feature flags.
            </p>
          </form>
        </div>
      </div>
    </div>
  );
};
