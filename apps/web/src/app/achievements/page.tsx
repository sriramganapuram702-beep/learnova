"use client";

import React, { useEffect, useState } from "react";
import { Award, CheckCircle2, Flame, Trophy } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";

export default function AchievementsPage() {
  const { user } = useAuth();
  const [achievements, setAchievements] = useState<any[]>([]);
  const [leaderboard, setLeaderboard] = useState<any[]>([]);

  useEffect(() => {
    apiFetch<{ achievements: any[]; leaderboard: any[] }>("/api/v1/analytics/achievements")
      .then((res) => {
        setAchievements(res.achievements || []);
        setLeaderboard(res.leaderboard || []);
      })
      .catch(() => {});
  }, []);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="card-surface p-6 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Achievements & Learning Milestones</h1>
            <p className="text-sm text-[var(--muted)]">
              XP is awarded for real assessments, coding runs, spaced repetition, and study consistency.
            </p>
          </div>
          <div className="flex items-center gap-6">
            <div className="text-center">
              <div className="text-2xl font-extrabold text-indigo-400">Level {user?.level}</div>
              <div className="text-xs text-[var(--muted)]">{user?.xp_points} XP</div>
            </div>
            <div className="text-center">
              <div className="text-2xl font-extrabold text-orange-400 flex items-center gap-1">
                <Flame className="w-5 h-5" /> {user?.current_streak}d
              </div>
              <div className="text-xs text-[var(--muted)]">Longest: {user?.longest_streak}d</div>
            </div>
          </div>
        </div>

        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 grid sm:grid-cols-2 gap-4">
            {achievements.map((a) => {
              const unlocked = Boolean(a.unlocked_at);
              return (
                <div
                  key={a.id}
                  className={`card-surface p-4 flex items-start gap-3 ${
                    unlocked ? "border-indigo-500/50 bg-indigo-500/5" : "opacity-60"
                  }`}
                >
                  <div className={`w-10 h-10 rounded-xl flex items-center justify-center shrink-0 ${unlocked ? "bg-indigo-600 text-white" : "bg-[var(--surface-2)] text-[var(--muted)]"}`}>
                    {unlocked ? <CheckCircle2 className="w-5 h-5" /> : <Award className="w-5 h-5" />}
                  </div>
                  <div>
                    <div className="font-bold text-sm">{a.title}</div>
                    <p className="text-xs text-[var(--muted)] mt-0.5">{a.description}</p>
                    <div className="text-[11px] font-semibold text-indigo-400 mt-1">+{a.xp_reward} XP</div>
                  </div>
                </div>
              );
            })}
          </div>

          <div className="lg:col-span-4 card-surface p-5 space-y-3 h-fit">
            <h2 className="font-bold flex items-center gap-2"><Trophy className="w-4 h-4 text-amber-400" /> Community XP Leaders</h2>
            <div className="space-y-2">
              {leaderboard.map((l, idx) => (
                <div key={idx} className="p-2.5 rounded-xl bg-[var(--surface-2)] flex items-center justify-between text-xs">
                  <span>
                    <strong className="mr-2">#{idx + 1}</strong> {l.full_name}
                  </span>
                  <span className="font-bold text-indigo-400">{l.xp_points} XP</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
