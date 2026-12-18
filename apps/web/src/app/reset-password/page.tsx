"use client";

import React, { Suspense, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import Link from "next/link";
import { Eye, EyeOff } from "lucide-react";
import { apiFetch } from "@/lib/api";

function ResetInner() {
  const search = useSearchParams();
  const router = useRouter();
  const [email, setEmail] = useState(search.get("email") || "");
  const [otp, setOtp] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);
  const token = search.get("token");

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>("/api/v1/auth/reset-password", {
        method: "POST",
        body: JSON.stringify(token ? { token, new_password: password } : { email, otp_code: otp, new_password: password }),
      });
      setMsg(res.message);
      setTimeout(() => router.push("/login"), 1200);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[var(--bg)]">
      <div className="card-surface w-full max-w-md p-6 sm:p-8">
        <h1 className="text-2xl font-bold">Choose a new password</h1>
        {err && <div className="mt-4 p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}
        {msg && <div className="mt-4 p-3 rounded-xl bg-emerald-500/10 text-emerald-400 text-sm">{msg}</div>}
        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {!token && (
            <>
              <div>
                <label htmlFor="reset-email" className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">Email</label>
                <input
                  id="reset-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="Email"
                  className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
                />
              </div>
              <div>
                <label htmlFor="reset-otp" className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">6-Digit OTP</label>
                <input
                  id="reset-otp"
                  type="text"
                  required
                  value={otp}
                  onChange={(e) => setOtp(e.target.value)}
                  placeholder="6-digit OTP code"
                  className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm font-mono"
                />
              </div>
            </>
          )}
          <div>
            <label htmlFor="reset-password" className="block text-xs font-semibold uppercase text-[var(--muted)] mb-1">New Password</label>
            <div className="relative">
              <input
                id="reset-password"
                type={showPassword ? "text" : "password"}
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="New password (8+ chars)"
                className="w-full px-3 pr-10 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
              />
              <button
                type="button"
                onClick={() => setShowPassword(!showPassword)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 p-1 rounded-lg text-[var(--muted)]"
              >
                {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
              </button>
            </div>
          </div>
          <button disabled={loading} className="w-full py-2.5 rounded-xl btn-primary text-sm font-semibold">
            {loading ? "Updating..." : "Reset Password"}
          </button>
        </form>
        <Link href="/login" className="block mt-4 text-center text-xs text-indigo-400 hover:underline">
          Back to Sign In
        </Link>
      </div>
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="min-h-screen flex items-center justify-center">Loading...</div>}>
      <ResetInner />
    </Suspense>
  );
}
