"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Award,
  BarChart3,
  Bell,
  BookOpen,
  Bot,
  Calendar,
  ChevronLeft,
  ChevronRight,
  Code2,
  FileSearch,
  FileText,
  GraduationCap,
  HelpCircle,
  LayoutDashboard,
  Layers,
  LogOut,
  Menu,
  Moon,
  NotebookPen,
  Search,
  Settings,
  Shield,
  Sparkles,
  Sun,
  Timer,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { apiFetch } from "@/lib/api";

const NAV_ITEMS = [
  { label: "Overview", href: "/dashboard", icon: LayoutDashboard },
  { label: "My Learning", href: "/learning", icon: Sparkles },
  { label: "My Subjects", href: "/subjects", icon: BookOpen },
  { label: "My Documents", href: "/documents", icon: FileText },
  { label: "AI Tutor", href: "/tutor", icon: Bot },
  { label: "AI Notes Generator", href: "/notes", icon: NotebookPen },
  { label: "Question Generator", href: "/questions", icon: HelpCircle },
  { label: "Previous Paper Analysis", href: "/papers", icon: FileSearch },
  { label: "Flashcards", href: "/flashcards", icon: Layers },
  { label: "Mock Exams", href: "/exams", icon: Timer },
  { label: "Study Planner", href: "/planner", icon: Calendar },
  { label: "Coding Lab", href: "/coding-lab", icon: Code2 },
  { label: "Learning Community", href: "/community", icon: Users },
  { label: "Analytics", href: "/analytics", icon: BarChart3 },
  { label: "Achievements", href: "/achievements", icon: Award },
  { label: "Settings", href: "/settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, theme, toggleTheme, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<any | null>(null);
  const [notifOpen, setNotifOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    } else if (!loading && user && !user.onboarding_completed && pathname !== "/onboarding") {
      router.replace("/onboarding");
    }
  }, [loading, user, pathname, router]);

  useEffect(() => {
    if (!user) return;
    apiFetch<{ notifications: any[]; unread_count: number }>("/api/v1/workspace/notifications")
      .then((res) => {
        setNotifications(res.notifications || []);
        setUnreadCount(res.unread_count || 0);
      })
      .catch(() => {});
  }, [user, pathname]);

  useEffect(() => {
    const trimmed = searchQuery.trim();
    if (trimmed.length < 2 || !user) {
      setSearchResults(null);
      return;
    }
    const timer = setTimeout(() => {
      apiFetch(`/api/v1/workspace/search?q=${encodeURIComponent(trimmed)}`)
        .then((data) => setSearchResults(data))
        .catch(() => setSearchResults(null));
    }, 250);
    return () => clearTimeout(timer);
  }, [searchQuery, user]);

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-[var(--bg)]">
        <div className="flex flex-col items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-indigo-600 animate-pulse" />
          <p className="text-sm text-[var(--muted)]">Loading Learnova workspace...</p>
        </div>
      </div>
    );
  }

  const navItems = [...NAV_ITEMS];
  if (user.role === "teacher" || user.role === "admin") {
    navItems.push({ label: "Teacher Dashboard", href: "/teacher", icon: GraduationCap });
  }
  if (user.role === "admin") {
    navItems.push({ label: "Admin Dashboard", href: "/admin", icon: Shield });
  }

  return (
    <div className="min-h-screen flex bg-[var(--bg)] text-[var(--fg)]">
      {/* Mobile overlay */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-50 h-screen flex flex-col border-r border-[var(--border)] bg-[var(--surface)] transition-all duration-200 ${
          collapsed ? "w-[74px]" : "w-64"
        } ${mobileOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"}`}
      >
        <div className="h-16 px-4 flex items-center justify-between border-b border-[var(--border)] shrink-0">
          <Link href="/dashboard" className="flex items-center gap-2.5 overflow-hidden">
            <div className="w-8 h-8 rounded-lg bg-indigo-600 text-white font-bold flex items-center justify-center shrink-0">
              L
            </div>
            {!collapsed && <span className="font-bold text-lg tracking-tight">Learnova</span>}
          </Link>
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="hidden lg:inline-flex p-1.5 rounded-lg hover:bg-[var(--surface-2)] text-[var(--muted)]"
            aria-label="Toggle sidebar"
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
          <button
            onClick={() => setMobileOpen(false)}
            className="lg:hidden p-1.5 rounded-lg hover:bg-[var(--surface-2)]"
            aria-label="Close sidebar"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-2.5 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(item.href + "/");
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                title={collapsed ? item.label : undefined}
                className={`flex items-center gap-3 px-3 py-2 rounded-xl text-sm font-medium transition-colors ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-[var(--muted)] hover:text-[var(--fg)] hover:bg-[var(--surface-2)]"
                }`}
              >
                <Icon className="w-4 h-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </Link>
            );
          })}
        </nav>

        {!collapsed && (
          <div className="p-3 m-2.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs">
            <div className="flex items-center justify-between font-semibold">
              <span>Level {user.level}</span>
              <span className="text-indigo-400">{user.xp_points} XP</span>
            </div>
            <div className="mt-1.5 h-1.5 rounded-full bg-black/20 overflow-hidden">
              <div
                className="h-full bg-indigo-500 rounded-full"
                style={{ width: `${Math.min(100, ((user.xp_points % 250) / 250) * 100)}%` }}
              />
            </div>
            <div className="mt-2 flex items-center justify-between text-[var(--muted)]">
              <span>Plan: <strong className="uppercase text-[var(--fg)]">{user.plan_tier}</strong></span>
              <span>🔥 {user.current_streak}d</span>
            </div>
          </div>
        )}
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-30 h-16 px-4 lg:px-6 border-b border-[var(--border)] bg-[var(--surface)]/95 backdrop-blur flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 flex-1 max-w-xl relative">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-2 rounded-lg hover:bg-[var(--surface-2)]"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-[var(--muted)] absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search subjects, documents, notes, coding problems..."
                className="w-full pl-9 pr-3 py-2 text-sm rounded-xl bg-[var(--surface-2)] border border-[var(--border)] focus:outline-none focus:border-indigo-500"
              />
              {searchResults && (
                <div className="absolute left-0 right-0 mt-2 p-3 rounded-xl bg-[var(--surface)] border border-[var(--border)] shadow-xl z-50 max-h-96 overflow-y-auto space-y-2 text-sm">
                  {["subjects", "documents", "notes", "coding_problems", "discussions"].every(
                    (k) => (searchResults[k] || []).length === 0
                  ) ? (
                    <p className="text-[var(--muted)] text-xs py-2">No matches found for "{searchQuery}"</p>
                  ) : (
                    <>
                      {searchResults.subjects?.map((s: any) => (
                        <Link key={s.id} href="/subjects" onClick={() => setSearchQuery("")} className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--surface-2)]">
                          <span className="text-xs uppercase text-indigo-400 mr-2">Subject</span>{s.name}
                        </Link>
                      ))}
                      {searchResults.documents?.map((d: any) => (
                        <Link key={d.id} href="/documents" onClick={() => setSearchQuery("")} className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--surface-2)]">
                          <span className="text-xs uppercase text-sky-400 mr-2">Document</span>{d.title}
                        </Link>
                      ))}
                      {searchResults.notes?.map((n: any) => (
                        <Link key={n.id} href="/notes" onClick={() => setSearchQuery("")} className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--surface-2)]">
                          <span className="text-xs uppercase text-emerald-400 mr-2">Note</span>{n.title}
                        </Link>
                      ))}
                      {searchResults.coding_problems?.map((p: any) => (
                        <Link key={p.id} href={`/coding-lab?problem=${p.id}`} onClick={() => setSearchQuery("")} className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--surface-2)]">
                          <span className="text-xs uppercase text-amber-400 mr-2">Code</span>{p.title} ({p.difficulty})
                        </Link>
                      ))}
                      {searchResults.discussions?.map((d: any) => (
                        <Link key={d.id} href="/community" onClick={() => setSearchQuery("")} className="block px-2.5 py-1.5 rounded-lg hover:bg-[var(--surface-2)]">
                          <span className="text-xs uppercase text-pink-400 mr-2">Community</span>{d.title}
                        </Link>
                      ))}
                    </>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 relative">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-xl hover:bg-[var(--surface-2)] text-[var(--muted)] hover:text-[var(--fg)]"
              aria-label="Toggle light/dark mode"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            <div className="relative">
              <button
                onClick={() => {
                  setNotifOpen(!notifOpen);
                  setProfileOpen(false);
                }}
                className="p-2 rounded-xl hover:bg-[var(--surface-2)] text-[var(--muted)] hover:text-[var(--fg)] relative"
                aria-label="Notifications"
              >
                <Bell className="w-4 h-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1 right-1 w-2 h-2 rounded-full bg-indigo-500" />
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl bg-[var(--surface)] border border-[var(--border)] shadow-xl p-3 z-50">
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-sm font-semibold">Notifications</span>
                    <button
                      onClick={() => {
                        apiFetch("/api/v1/workspace/notifications/read-all", { method: "POST" }).then(() => {
                          setUnreadCount(0);
                          setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
                        });
                      }}
                      className="text-xs text-indigo-400 hover:underline"
                    >
                      Mark all read
                    </button>
                  </div>
                  <div className="space-y-2 max-h-72 overflow-y-auto">
                    {notifications.length === 0 ? (
                      <p className="text-xs text-[var(--muted)] py-3 text-center">No notifications yet.</p>
                    ) : (
                      notifications.map((n) => (
                        <div
                          key={n.id}
                          className={`p-2.5 rounded-lg text-xs border ${
                            n.is_read ? "border-transparent bg-[var(--surface-2)]/50" : "border-indigo-500/30 bg-indigo-500/10"
                          }`}
                        >
                          <div className="font-semibold">{n.title}</div>
                          <div className="text-[var(--muted)] mt-0.5">{n.message}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <div className="relative">
              <button
                onClick={() => {
                  setProfileOpen(!profileOpen);
                  setNotifOpen(false);
                }}
                className="flex items-center gap-2 pl-2 pr-3 py-1.5 rounded-xl hover:bg-[var(--surface-2)] border border-[var(--border)] text-sm"
              >
                <div className="w-7 h-7 rounded-lg bg-indigo-600/20 text-indigo-400 font-bold flex items-center justify-center">
                  {user.full_name?.charAt(0)?.toUpperCase() || "U"}
                </div>
                <span className="hidden sm:inline font-medium max-w-[120px] truncate">{user.full_name}</span>
              </button>
              {profileOpen && (
                <div className="absolute right-0 mt-2 w-56 rounded-xl bg-[var(--surface)] border border-[var(--border)] shadow-xl p-2 z-50 text-sm">
                  <div className="px-3 py-2 border-b border-[var(--border)]">
                    <div className="font-semibold truncate">{user.full_name}</div>
                    <div className="text-xs text-[var(--muted)] truncate">{user.email}</div>
                    <span className="inline-block mt-1 text-[10px] uppercase px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 font-semibold">
                      {user.role} • {user.plan_tier}
                    </span>
                  </div>
                  <Link href="/settings" onClick={() => setProfileOpen(false)} className="flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-[var(--surface-2)] mt-1">
                    <Settings className="w-4 h-4" /> Settings & Profile
                  </Link>
                  <button
                    onClick={logout}
                    className="w-full flex items-center gap-2 px-3 py-2 rounded-lg hover:bg-red-500/10 text-red-400 text-left"
                  >
                    <LogOut className="w-4 h-4" /> Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1600px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
}
