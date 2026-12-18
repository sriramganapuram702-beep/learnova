"use client";

import React, { useEffect, useState } from "react";
import { Bookmark, Flag, Heart, MessageSquare, Plus, Users } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function CommunityPage() {
  const [groups, setGroups] = useState<any[]>([]);
  const [discussions, setDiscussions] = useState<any[]>([]);
  const [groupName, setGroupName] = useState("");
  const [groupSubject, setGroupSubject] = useState("");

  const [postTitle, setPostTitle] = useState("");
  const [postContent, setPostContent] = useState("");
  const [postTag, setPostTag] = useState("General");
  const [postType, setPostType] = useState("doubt");

  const [activeComments, setActiveComments] = useState<Record<string, any[]>>({});
  const [commentText, setCommentText] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState("");

  async function loadAll() {
    const [gRes, dRes] = await Promise.all([
      apiFetch<{ groups: any[] }>("/api/v1/community/groups"),
      apiFetch<{ discussions: any[] }>("/api/v1/community/discussions"),
    ]);
    setGroups(gRes.groups || []);
    setDiscussions(dRes.discussions || []);
  }

  useEffect(() => {
    loadAll().catch(() => {});
  }, []);

  async function createGroup(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/api/v1/community/groups", {
      method: "POST",
      body: JSON.stringify({ name: groupName, subject_area: groupSubject }),
    });
    setGroupName("");
    setGroupSubject("");
    await loadAll();
  }

  async function createPost(e: React.FormEvent) {
    e.preventDefault();
    await apiFetch("/api/v1/community/discussions", {
      method: "POST",
      body: JSON.stringify({ title: postTitle, content: postContent, subject_tag: postTag, post_type: postType }),
    });
    setPostTitle("");
    setPostContent("");
    await loadAll();
  }

  async function toggleLike(id: string) {
    await apiFetch(`/api/v1/community/discussions/${id}/like`, { method: "POST" });
    await loadAll();
  }

  async function toggleBookmark(id: string) {
    await apiFetch(`/api/v1/community/discussions/${id}/bookmark`, { method: "POST" });
    await loadAll();
  }

  async function loadComments(id: string) {
    const res = await apiFetch<{ comments: any[] }>(`/api/v1/community/discussions/${id}/comments`);
    setActiveComments((prev) => ({ ...prev, [id]: res.comments || [] }));
  }

  async function addComment(id: string) {
    const txt = (commentText[id] || "").trim();
    if (!txt) return;
    await apiFetch(`/api/v1/community/discussions/${id}/comments`, {
      method: "POST",
      body: JSON.stringify({ content: txt }),
    });
    setCommentText((prev) => ({ ...prev, [id]: "" }));
    await loadComments(id);
    await loadAll();
  }

  async function reportPost(id: string) {
    const reason = prompt("Reason for reporting this post:");
    if (!reason) return;
    await apiFetch("/api/v1/community/report", {
      method: "POST",
      body: JSON.stringify({ target_type: "discussion", target_id: id, reason }),
    });
    setMsg("Report submitted to moderators.");
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div>
          <h1 className="text-2xl font-bold">Learning Community</h1>
          <p className="text-sm text-[var(--muted)]">
            Join study groups, discuss doubts, share public study notes, and challenge peers. Private files remain strictly isolated.
          </p>
        </div>

        {msg && <div className="p-3 rounded-xl bg-emerald-500/10 text-emerald-400 text-sm">{msg}</div>}

        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-4">
            <form onSubmit={createGroup} className="card-surface p-4 space-y-3">
              <div className="font-bold text-sm flex items-center gap-1.5"><Users className="w-4 h-4 text-indigo-400" /> Create Study Group</div>
              <input required value={groupName} onChange={(e) => setGroupName(e.target.value)} placeholder="Group Name" className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
              <input required value={groupSubject} onChange={(e) => setGroupSubject(e.target.value)} placeholder="Subject Area" className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
              <button className="w-full py-2 rounded-xl btn-primary text-xs font-semibold">Create Group</button>
            </form>

            <div className="card-surface p-4 space-y-2">
              <div className="font-bold text-sm">Study Groups</div>
              {groups.map((g) => (
                <div key={g.id} className="p-3 rounded-xl bg-[var(--surface-2)] flex items-center justify-between text-xs">
                  <div>
                    <div className="font-semibold">{g.name}</div>
                    <div className="text-[var(--muted)]">{g.subject_area} • {g.member_count} members</div>
                  </div>
                  {!g.is_member && (
                    <button
                      onClick={() => apiFetch(`/api/v1/community/groups/${g.id}/join`, { method: "POST" }).then(loadAll)}
                      className="px-2.5 py-1 rounded-lg btn-primary"
                    >
                      Join
                    </button>
                  )}
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-8 space-y-5">
            <form onSubmit={createPost} className="card-surface p-5 space-y-3">
              <div className="font-bold text-sm flex items-center gap-1.5"><Plus className="w-4 h-4 text-indigo-400" /> Start a Discussion or Share Notes</div>
              <div className="grid sm:grid-cols-3 gap-2">
                <input required value={postTitle} onChange={(e) => setPostTitle(e.target.value)} placeholder="Post Title" className="sm:col-span-2 px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
                <select value={postType} onChange={(e) => setPostType(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
                  <option value="doubt">Doubt</option>
                  <option value="notes">Shared Notes</option>
                  <option value="flashcards">Flashcards</option>
                  <option value="challenge">Study Challenge</option>
                  <option value="discussion">Discussion</option>
                </select>
              </div>
              <input value={postTag} onChange={(e) => setPostTag(e.target.value)} placeholder="Subject Tag" className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
              <textarea required rows={3} value={postContent} onChange={(e) => setPostContent(e.target.value)} placeholder="Write your question, notes, or explanation..." className="w-full px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm" />
              <button className="px-5 py-2 rounded-xl btn-primary text-xs font-semibold">Publish Post</button>
            </form>

            <div className="space-y-3">
              {discussions.map((d) => (
                <div key={d.id} className="card-surface p-5 space-y-3">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <span className="text-[10px] uppercase px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-400 font-semibold mr-2">
                        {d.post_type} • {d.subject_tag}
                      </span>
                      <h3 className="font-bold text-base mt-1">{d.title}</h3>
                      <div className="text-xs text-[var(--muted)]">by {d.author_name} ({d.author_role})</div>
                    </div>
                    <button onClick={() => reportPost(d.id)} className="p-1.5 rounded-lg hover:bg-[var(--surface-2)] text-[var(--muted)]" title="Report post">
                      <Flag className="w-3.5 h-3.5" />
                    </button>
                  </div>
                  <p className="text-sm whitespace-pre-wrap">{d.content}</p>
                  <div className="flex items-center gap-4 text-xs text-[var(--muted)] pt-2 border-t border-[var(--border)]">
                    <button onClick={() => toggleLike(d.id)} className={`flex items-center gap-1 ${d.liked_by_me ? "text-pink-400 font-semibold" : ""}`}>
                      <Heart className="w-3.5 h-3.5" /> {d.likes_count}
                    </button>
                    <button onClick={() => loadComments(d.id)} className="flex items-center gap-1 hover:text-[var(--fg)]">
                      <MessageSquare className="w-3.5 h-3.5" /> {d.comments_count} Comments
                    </button>
                    <button onClick={() => toggleBookmark(d.id)} className={`flex items-center gap-1 ${d.bookmarked_by_me ? "text-amber-400 font-semibold" : ""}`}>
                      <Bookmark className="w-3.5 h-3.5" /> Save
                    </button>
                  </div>

                  {activeComments[d.id] && (
                    <div className="pt-2 space-y-2">
                      {activeComments[d.id].map((c) => (
                        <div key={c.id} className="p-2.5 rounded-xl bg-[var(--surface-2)] text-xs">
                          <strong>{c.author_name}:</strong> {c.content}
                        </div>
                      ))}
                      <div className="flex gap-2">
                        <input
                          value={commentText[d.id] || ""}
                          onChange={(e) => setCommentText((p) => ({ ...p, [d.id]: e.target.value }))}
                          placeholder="Write a reply..."
                          className="flex-1 px-3 py-1.5 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-xs"
                        />
                        <button onClick={() => addComment(d.id)} className="px-3 py-1.5 rounded-xl btn-primary text-xs">Reply</button>
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
