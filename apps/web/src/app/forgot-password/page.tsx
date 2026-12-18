"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setErr("");
    setMsg("");
    setLoading(true);
    try {
      const res = await apiFetch<{ message: string }>("/api/v1/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMsg(res.message);
      setTimeout(() => router.push(`/reset-password?email=${encodeURIComponent(email)}`), 1200);
    } catch (e2) {
      setErr((e2 as Error).message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[var(--bg)]">
      <div className="card-surface w-full max-w-md p-6 sm:p-8">
        <h1 className="text-2xl font-bold">Reset your password</h1>
        <p className="text-sm text-[var(--muted)] mt-1">Enter your registered email to receive a reset code.</p>
        {err && <div className="mt-4 p-3 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}
        {msg && <div className="mt-4 p-3 rounded-xl bg-emerald-500/10 text-emerald-400 text-sm">{msg}</div>}
        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="w-full px-3 py-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
          />
          <button disabled={loading} className="w-full py-2.5 rounded-xl btn-primary text-sm font-semibold">
            {loading ? "Sending..." : "Send Reset Code"}
          </button>
        </form>
        <Link href="/login" className="block mt-4 text-center text-xs text-indigo-400 hover:underline">
          Back to Sign In
        </Link>
      </div>
    </div>
  );
}
