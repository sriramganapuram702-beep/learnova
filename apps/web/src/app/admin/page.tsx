"use client";

import React, { useEffect, useState } from "react";
import { Shield } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function AdminPage() {
  const [data, setData] = useState<any | null>(null);
  const [err, setErr] = useState("");

  async function loadAll() {
    try {
      const res = await apiFetch("/api/v1/admin/overview");
      setData(res);
    } catch (e) {
      setErr((e as Error).message);
    }
  }

  useEffect(() => {
    loadAll();
  }, []);

  async function updateUser(id: string, body: any) {
    await apiFetch(`/api/v1/admin/users/${id}`, { method: "PATCH", body: JSON.stringify(body) });
    await loadAll();
  }

  async function resolveReport(id: string, hideContent: boolean) {
    await apiFetch(`/api/v1/admin/reports/${id}`, {
      method: "POST",
      body: JSON.stringify({ status: "actioned", hide_content: hideContent }),
    });
    await loadAll();
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold flex items-center gap-2"><Shield className="w-6 h-6 text-indigo-400" /> Admin Control Center</h1>
          <p className="text-sm text-[var(--muted)]">Users, roles, plans, moderation, AI/compiler/storage telemetry, and audit logs.</p>
        </div>

        {err && <div className="p-4 rounded-xl bg-red-500/10 text-red-400 text-sm">{err}</div>}

        {data && (
          <>
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="card-surface p-4">
                <div className="text-xs text-[var(--muted)]">Registered Users</div>
                <div className="text-2xl font-bold mt-1">{data.metrics.users.total}</div>
                <div className="text-xs text-[var(--muted)]">{data.metrics.users.active} active</div>
              </div>
              <div className="card-surface p-4">
                <div className="text-xs text-[var(--muted)]">AI Calls & Tokens</div>
                <div className="text-2xl font-bold mt-1">{data.metrics.ai_usage.total_calls}</div>
                <div className="text-xs text-[var(--muted)]">{Number(data.metrics.ai_usage.in_tok) + Number(data.metrics.ai_usage.out_tok)} tokens</div>
              </div>
              <div className="card-surface p-4">
                <div className="text-xs text-[var(--muted)]">Compiler Runs</div>
                <div className="text-2xl font-bold mt-1">{data.metrics.compiler_usage.total_runs}</div>
                <div className="text-xs text-[var(--muted)]">{data.metrics.compiler_usage.accepted} accepted</div>
              </div>
              <div className="card-surface p-4">
                <div className="text-xs text-[var(--muted)]">Document Storage</div>
                <div className="text-2xl font-bold mt-1">{data.metrics.storage.total_docs} files</div>
                <div className="text-xs text-[var(--muted)]">{Math.round(Number(data.metrics.storage.total_bytes) / 1024)} KB</div>
              </div>
            </div>

            <div className="card-surface p-5 space-y-3 overflow-x-auto">
              <h2 className="font-bold">User & Subscription Management</h2>
              <table className="w-full text-xs text-left">
                <thead>
                  <tr className="border-b border-[var(--border)] text-[var(--muted)]">
                    <th className="py-2">User</th>
                    <th>Role</th>
                    <th>Plan</th>
                    <th>Status</th>
                  </tr>
                </thead>
                <tbody>
                  {data.users.map((u: any) => (
                    <tr key={u.id} className="border-b border-[var(--border)]/50">
                      <td className="py-2.5">
                        <div className="font-semibold">{u.full_name}</div>
                        <div className="text-[var(--muted)]">{u.email}</div>
                      </td>
                      <td>
                        <select value={u.role} onChange={(e) => updateUser(u.id, { role: e.target.value })} className="px-2 py-1 rounded bg-[var(--surface-2)] border border-[var(--border)]">
                          <option value="student">student</option>
                          <option value="teacher">teacher</option>
                          <option value="admin">admin</option>
                        </select>
                      </td>
                      <td>
                        <select value={u.plan_tier} onChange={(e) => updateUser(u.id, { plan_tier: e.target.value })} className="px-2 py-1 rounded bg-[var(--surface-2)] border border-[var(--border)]">
                          <option value="free">free</option>
                          <option value="premium">premium</option>
                          <option value="admin">admin</option>
                        </select>
                      </td>
                      <td>
                        <button onClick={() => updateUser(u.id, { is_active: !u.is_active })} className={`px-2.5 py-1 rounded ${u.is_active ? "bg-emerald-500/15 text-emerald-400" : "bg-red-500/15 text-red-400"}`}>
                          {u.is_active ? "Active" : "Suspended"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="grid lg:grid-cols-2 gap-6">
              <div className="card-surface p-5 space-y-2">
                <h2 className="font-bold">Moderation Reports</h2>
                {data.reports.map((r: any) => (
                  <div key={r.id} className="p-3 rounded-xl bg-[var(--surface-2)] text-xs flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold">{r.target_type} • {r.status}</div>
                      <div className="text-[var(--muted)]">{r.reason} (by {r.reporter_email})</div>
                    </div>
                    {r.status === "open" && (
                      <button onClick={() => resolveReport(r.id, true)} className="px-2.5 py-1 rounded bg-red-500/20 text-red-300">
                        Hide & Resolve
                      </button>
                    )}
                  </div>
                ))}
              </div>

              <div className="card-surface p-5 space-y-2">
                <h2 className="font-bold">Recent Audit Logs</h2>
                <div className="max-h-64 overflow-y-auto space-y-1.5">
                  {data.audit_logs.map((al: any) => (
                    <div key={al.id} className="p-2 rounded-lg bg-[var(--surface-2)] text-xs flex justify-between">
                      <span><strong>{al.action}</strong> ({al.user_email || "system"})</span>
                      <span className="text-[var(--muted)]">{String(al.created_at).slice(0, 16)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </AppShell>
  );
}
