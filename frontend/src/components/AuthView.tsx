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
  Clock,
} from "lucide-react";
import { Logo } from "./Logo";
import { API, ApiError } from "../services/api";
import { AuthUser } from "../types";

interface AuthViewProps {
  onAuthenticated: (user: AuthUser) => void;
}

type AuthMode = "login" | "register" | "verify-otp" | "forgot-password" | "reset-password";

interface RateLimitState {
  untilMs: number;
  totalSeconds: number;
  mode: AuthMode;
  action: "submit" | "resend";
  email: string;
  message: string;
}

function formatCountdown(totalSeconds: number): string {
  const secs = Math.max(0, Math.ceil(totalSeconds));
  if (secs < 60) return `${secs}s`;
  if (secs < 3600) {
    const mins = Math.floor(secs / 60);
    const rem = secs % 60;
    return rem === 0 ? `${mins}m` : `${mins}m ${String(rem).padStart(2, "0")}s`;
  }
  const hours = Math.floor(secs / 3600);
  const mins = Math.floor((secs % 3600) / 60);
  return mins === 0 ? `${hours}h` : `${hours}h ${mins}m`;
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
  const [mode, setMode] = useState<AuthMode>("login");
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [otpCode, setOtpCode] = useState("");
  const [otpNotice, setOtpNotice] = useState<string | null>(null);
  const [resendUntilMs, setResendUntilMs] = useState<number | null>(null);
  const [resendCooldown, setResendCooldown] = useState(0);
  const [rateLimit, setRateLimit] = useState<RateLimitState | null>(null);
  const [rateLimitRemaining, setRateLimitRemaining] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [turnstileSiteKey, setTurnstileSiteKey] = useState<string | null>(null);
  const [turnstileToken, setTurnstileToken] = useState<string>("");
  const turnstileContainerRef = useRef<HTMLDivElement>(null);
  const turnstileWidgetRef = useRef<string | undefined>(undefined);

  const startResendCooldown = (seconds: number) => {
    const secs = Math.max(1, Math.ceil(seconds));
    setResendUntilMs(Date.now() + secs * 1000);
    setResendCooldown(secs);
  };

  const activateRateLimit = (err: ApiError, action: "submit" | "resend", targetMode: AuthMode) => {
    const retrySeconds = Math.max(1, Math.ceil(err.retryAfter || 60));
    setRateLimit({
      untilMs: Date.now() + retrySeconds * 1000,
      totalSeconds: retrySeconds,
      mode: targetMode,
      action,
      email: email.trim().toLowerCase(),
      message: err.message,
    });
    setRateLimitRemaining(retrySeconds);
    setError(null);
  };

  const handleEmailChange = (nextEmail: string) => {
    setEmail(nextEmail);
    if (rateLimit && nextEmail.trim().toLowerCase() !== rateLimit.email) {
      setRateLimit(null);
      setRateLimitRemaining(0);
    }
  };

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
    if (resendUntilMs === null && rateLimit === null) return;

    const syncTimers = () => {
      const now = Date.now();
      if (resendUntilMs !== null) {
        const nextResend = Math.max(0, Math.ceil((resendUntilMs - now) / 1000));
        setResendCooldown(nextResend);
        if (nextResend === 0) {
          setResendUntilMs(null);
        }
      }
      if (rateLimit !== null) {
        const nextRate = Math.max(0, Math.ceil((rateLimit.untilMs - now) / 1000));
        setRateLimitRemaining(nextRate);
        if (nextRate === 0) {
          setRateLimit(null);
        }
      }
    };

    const timer = window.setInterval(syncTimers, 250);
    window.addEventListener("focus", syncTimers);
    document.addEventListener("visibilitychange", syncTimers);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("focus", syncTimers);
      document.removeEventListener("visibilitychange", syncTimers);
    };
  }, [resendUntilMs, rateLimit]);

  const activeRateLimit =
    rateLimit && rateLimit.mode === mode && rateLimitRemaining > 0 ? rateLimit : null;
  const submitBlockedByRateLimit = Boolean(activeRateLimit && activeRateLimit.action === "submit");
  const effectiveResendWait =
    activeRateLimit && activeRateLimit.action === "resend"
      ? Math.max(resendCooldown, rateLimitRemaining)
      : resendCooldown;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitBlockedByRateLimit) return;
    const currentMode = mode;
    setError(null);
    setLoading(true);
    try {
      if (currentMode === "register") {
        const res = await API.register({
          email,
          password,
          full_name: fullName,
          turnstile_token: turnstileToken || undefined,
        });
        setEmail(res.email);
        setOtpCode("");
        setOtpNotice(res.message);
        startResendCooldown(res.cooldown_seconds ?? 30);
        setRateLimit(null);
        setRateLimitRemaining(0);
        setTurnstileToken("");
        setMode("verify-otp");
        return;
      }

      if (currentMode === "verify-otp") {
        const res = await API.verifyOtp({ email, otp: otpCode.trim() });
        onAuthenticated(res.user);
        return;
      }

      if (currentMode === "forgot-password") {
        const res = await API.forgotPassword({
          email,
          turnstile_token: turnstileToken || undefined,
        });
        setEmail(res.email);
        setOtpCode("");
        setNewPassword("");
        setConfirmPassword("");
        setOtpNotice(res.message);
        startResendCooldown(res.cooldown_seconds ?? 30);
        setRateLimit(null);
        setRateLimitRemaining(0);
        setTurnstileToken("");
        setMode("reset-password");
        return;
      }

      if (currentMode === "reset-password") {
        if (newPassword !== confirmPassword) {
          setError("New passwords do not match.");
          return;
        }
        const res = await API.resetPassword({
          email,
          otp: otpCode.trim(),
          new_password: newPassword,
        });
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
        startResendCooldown(err.cooldownSeconds ?? 30);
        setRateLimit(null);
        setRateLimitRemaining(0);
        setMode("verify-otp");
        setError(null);
      } else if (err instanceof ApiError && err.status === 429 && err.retryAfter) {
        activateRateLimit(err, "submit", currentMode);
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
    if (effectiveResendWait > 0) return;
    const currentMode = mode;
    setError(null);
    setLoading(true);
    try {
      if (currentMode === "reset-password") {
        const res = await API.forgotPassword({
          email,
          turnstile_token: turnstileToken || undefined,
        });
        setOtpNotice(res.message);
        startResendCooldown(res.cooldown_seconds ?? 30);
        if (rateLimit?.action === "resend") {
          setRateLimit(null);
          setRateLimitRemaining(0);
        }
        return;
      }

      const res = await API.resendOtp({
        email,
        turnstile_token: turnstileToken || undefined,
      });
      if (res.already_verified) {
        setMode("login");
        setOtpNotice(res.message);
      } else {
        setOtpNotice(res.message);
        startResendCooldown(res.cooldown_seconds ?? 30);
        if (rateLimit?.action === "resend") {
          setRateLimit(null);
          setRateLimitRemaining(0);
        }
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 429 && err.retryAfter) {
        activateRateLimit(
          err,
          "resend",
          currentMode === "reset-password" ? "reset-password" : "verify-otp",
        );
      } else {
        setError(err instanceof Error ? err.message : "Could not resend OTP.");
      }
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
          {mode === "login" || mode === "register" ? (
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
                <span className="font-headline-sm text-on-surface">
                  {mode === "forgot-password"
                    ? "Recover Account"
                    : mode === "reset-password"
                      ? "Reset Password"
                      : "Verify Email OTP"}
                </span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setMode(mode === "reset-password" ? "forgot-password" : "login");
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

            {mode === "login" || mode === "register" || mode === "forgot-password" ? (
              <>
                {mode === "forgot-password" && (
                  <p className="text-xs text-on-surface-variant leading-relaxed">
                    Enter your account email and we will send a 6-digit security code via Resend so you can set a new password.
                  </p>
                )}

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
                      onChange={(e) => handleEmailChange(e.target.value)}
                      placeholder="you@domain.com"
                      className="w-full input-luxury pl-11"
                    />
                  </div>
                </div>

                {(mode === "login" || mode === "register") && (
                  <div>
                    <div className="flex items-center justify-between mb-1.5">
                      <label className="text-xs font-medium text-outline">
                        Password
                      </label>
                      {mode === "login" && (
                        <button
                          type="button"
                          onClick={() => {
                            setMode("forgot-password");
                            setError(null);
                            setOtpNotice(null);
                          }}
                          className="text-xs font-medium text-primary hover:underline cursor-pointer"
                        >
                          Forgot password?
                        </button>
                      )}
                    </div>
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
                )}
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
                    {mode === "reset-password" ? "6-Digit Reset Code" : "6-Digit Verification Code"} for{" "}
                    <strong className="text-on-surface">{email}</strong>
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

                {mode === "reset-password" && (
                  <>
                    <div>
                      <label className="text-xs font-medium text-outline block mb-1.5">
                        New Password
                      </label>
                      <div className="relative">
                        <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                        <input
                          type="password"
                          required
                          minLength={6}
                          autoComplete="new-password"
                          value={newPassword}
                          onChange={(e) => setNewPassword(e.target.value)}
                          placeholder="Minimum 6 characters"
                          className="w-full input-luxury pl-11"
                        />
                      </div>
                    </div>

                    <div>
                      <label className="text-xs font-medium text-outline block mb-1.5">
                        Confirm New Password
                      </label>
                      <div className="relative">
                        <Lock className="w-4 h-4 text-outline absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
                        <input
                          type="password"
                          required
                          minLength={6}
                          autoComplete="new-password"
                          value={confirmPassword}
                          onChange={(e) => setConfirmPassword(e.target.value)}
                          placeholder="Re-enter new password"
                          className="w-full input-luxury pl-11"
                        />
                      </div>
                    </div>
                  </>
                )}
              </>
            )}

            {turnstileSiteKey && mode !== "login" && (
              <div ref={turnstileContainerRef} className="pt-1 flex justify-center" />
            )}

            {activeRateLimit ? (
              <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-400/35 text-xs space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2 text-amber-200 font-semibold">
                    <Clock className="w-4 h-4 text-amber-300 shrink-0" />
                    <span>Rate Limit Cooldown</span>
                  </div>
                  <span className="px-2 py-0.5 rounded-md bg-amber-500/20 text-amber-100 font-mono font-semibold tabular-nums">
                    {formatCountdown(rateLimitRemaining)}
                  </span>
                </div>
                <p className="text-amber-100/80 leading-relaxed">
                  Too many attempts. Retry unlocks automatically in{" "}
                  <strong className="text-amber-100 tabular-nums">
                    {formatCountdown(rateLimitRemaining)}
                  </strong>
                  .
                </p>
                <div className="h-1 w-full rounded-full bg-white/10 overflow-hidden">
                  <div
                    className="h-full bg-amber-400 transition-all duration-300"
                    style={{
                      width: `${Math.max(
                        0,
                        Math.min(100, (rateLimitRemaining / activeRateLimit.totalSeconds) * 100),
                      )}%`,
                    }}
                  />
                </div>
              </div>
            ) : (
              error && (
                <div className="p-3 rounded-xl bg-error-container/30 border border-error/40 text-xs text-error">
                  {error}
                </div>
              )
            )}

            <button
              type="submit"
              disabled={
                loading ||
                submitBlockedByRateLimit ||
                ((mode === "verify-otp" || mode === "reset-password") && otpCode.length !== 6)
              }
              className="btn-primary w-full py-2.5 disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {submitBlockedByRateLimit ? (
                <Clock className="w-4 h-4" />
              ) : (
                <ShieldCheck className="w-4 h-4" />
              )}
              <span className={submitBlockedByRateLimit ? "tabular-nums" : undefined}>
                {loading
                  ? mode === "register" || mode === "forgot-password"
                    ? "Sending..."
                    : "Verifying..."
                  : submitBlockedByRateLimit
                    ? `Try again in ${formatCountdown(rateLimitRemaining)}`
                    : mode === "verify-otp"
                      ? "Verify Code & Enter Workspace"
                      : mode === "register"
                        ? "Send Verification Code"
                        : mode === "forgot-password"
                          ? "Send Recovery Code"
                          : mode === "reset-password"
                            ? "Reset Password & Sign In"
                            : "Sign In to Workspace"}
              </span>
            </button>

            {(mode === "verify-otp" || mode === "reset-password") && (
              <button
                type="button"
                disabled={effectiveResendWait > 0 || loading}
                onClick={() => void handleResendOtp()}
                className="btn-secondary w-full py-2 text-xs disabled:opacity-60 disabled:cursor-not-allowed"
              >
                {effectiveResendWait > 0 ? (
                  <Clock className="w-3.5 h-3.5" />
                ) : (
                  <RefreshCw className="w-3.5 h-3.5" />
                )}
                <span className="tabular-nums">
                  {effectiveResendWait > 0
                    ? `Resend OTP in ${formatCountdown(effectiveResendWait)}`
                    : mode === "reset-password"
                      ? "Resend Reset Code"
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
