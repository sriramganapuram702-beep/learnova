"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { CheckCircle2, MailCheck } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";

function VerifyEmailInner() {
  const search = useSearchParams();
  const router = useRouter();
  const { refreshUser } = useAuth();
  const [email, setEmail] = useState(search.get("email") || "");
  const [otp, setOtp] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    const token = search.get("token");
    if (token) {
      setLoading(true);
      apiFetch("/api/v1/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ token }),
      })
        .then(async () => {
          await refreshUser();
          setMessage("Email verified! Redirecting to onboarding...");
          setTimeout(() => router.push("/onboarding"), 1000);
        })
        .catch((err) => setError((err as Error).message))
        .finally(() => setLoading(false));
    }
  }, [search, router, refreshUser]);

  async function handleVerify(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);
    try {
      await apiFetch("/api/v1/auth/verify-email", {
        method: "POST",
        body: JSON.stringify({ email, otp_code: otp }),
      });
      await refreshUser();
      router.push("/onboarding");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  }

  async function handleResend() {
    setError("");
    setMessage("");
    try {
      const res = await apiFetch<{ message: string }>("/api/v1/auth/resend-verification", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMessage(res.message);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[var(--bg)]">
      <div className="card-surface w-full max-w-md p-6 sm:p-8">
        <div className="w-11 h-11 rounded-xl bg-indigo-500/15 text-indigo-400 flex items-center justify-center mb-4">
          <MailCheck className="w-6 h-6" />
        </div>
        <h1 className="text-2xl font-bold">Verify your email</h1>
        <p className="text-sm text-[var(--muted)] mt-1">Enter the 6-digit verification code sent to your inbox.</p>

        {error && <div className="mt-4 p-3 rounded-xl bg-red-500/10 border border-red-500/30 text-red-400 text-sm">{error}</div>}
        {message && (
          <div className="mt-4 p-3 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-sm flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" /> {message}
          </div>
        )}

        <form onSubmit={handleVerify} className="mt-5 space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1.5">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1.5">6-Digit OTP Code</label>
            <input
              type="text"
              required
              value={otp}
              onChange={(e) => setOtp(e.target.value)}
              placeholder="123456"
              className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm tracking-widest font-mono"
            />
          </div>
          <button type="submit" disabled={loading} className="w-full py-2.5 rounded-xl btn-primary font-semibold text-sm">
            {loading ? "Verifying..." : "Verify & Continue"}
          </button>
        </form>

        <div className="mt-4 flex items-center justify-between text-xs text-[var(--muted)]">
          <button onClick={handleResend} className="text-indigo-400 hover:underline">
            Resend code
          </button>
          <Link href="/login" className="hover:underline">Back to Login</Link>
        </div>
      </div>
    </div>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<div className="min-h-screen flex items-center justify-center">Loading...</div>}>
      <VerifyEmailInner />
    </Suspense>
  );
}
