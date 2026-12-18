"use client";

import React, { useEffect, useState } from "react";
import { Bookmark, Layers, Plus, Shuffle, Sparkles } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { apiFetch } from "@/lib/api";

export default function FlashcardsPage() {
  const [decks, setDecks] = useState<any[]>([]);
  const [stats, setStats] = useState({ total_reviews: 0, retention_pct: 0 });
  const [activeDeckId, setActiveDeckId] = useState<string | null>(null);
  const [cards, setCards] = useState<any[]>([]);
  const [index, setIndex] = useState(0);
  const [flipped, setFlipped] = useState(false);

  const [genTopic, setGenTopic] = useState("");
  const [cardType, setCardType] = useState("qa");
  const [newFront, setNewFront] = useState("");
  const [newBack, setNewBack] = useState("");
  const [busy, setBusy] = useState(false);

  async function loadDecks() {
    const res = await apiFetch<{ decks: any[]; stats: any }>("/api/v1/flashcards/decks");
    setDecks(res.decks || []);
    setStats(res.stats || { total_reviews: 0, retention_pct: 0 });
    if (!activeDeckId && res.decks?.length) {
      setActiveDeckId(res.decks[0].id);
    }
  }

  useEffect(() => {
    loadDecks().catch(() => {});
  }, []);

  useEffect(() => {
    if (!activeDeckId) return;
    apiFetch<{ cards: any[] }>(`/api/v1/flashcards/decks/${activeDeckId}/cards`).then((r) => {
      setCards(r.cards || []);
      setIndex(0);
      setFlipped(false);
    });
  }, [activeDeckId]);

  async function generateDeck(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await apiFetch<{ deck: any }>("/api/v1/flashcards/decks/generate", {
        method: "POST",
        body: JSON.stringify({ topic: genTopic, card_type: cardType, count: 8 }),
      });
      setGenTopic("");
      await loadDecks();
      setActiveDeckId(res.deck.id);
    } finally {
      setBusy(false);
    }
  }

  async function addManualCard(e: React.FormEvent) {
    e.preventDefault();
    if (!activeDeckId || !newFront.trim() || !newBack.trim()) return;
    await apiFetch("/api/v1/flashcards/cards", {
      method: "POST",
      body: JSON.stringify({ deck_id: activeDeckId, card_type: cardType, front_text: newFront, back_text: newBack }),
    });
    setNewFront("");
    setNewBack("");
    const r = await apiFetch<{ cards: any[] }>(`/api/v1/flashcards/decks/${activeDeckId}/cards`);
    setCards(r.cards || []);
    await loadDecks();
  }

  async function rateCard(rating: "easy" | "medium" | "difficult") {
    const card = cards[index];
    if (!card) return;
    await apiFetch(`/api/v1/flashcards/cards/${card.id}/review`, {
      method: "POST",
      body: JSON.stringify({ rating }),
    });
    setFlipped(false);
    setIndex((prev) => (prev + 1) % Math.max(1, cards.length));
    await loadDecks();
  }

  async function toggleBookmark(cardId: string) {
    await apiFetch(`/api/v1/flashcards/cards/${cardId}/bookmark`, { method: "POST" });
    setCards((prev) => prev.map((c) => (c.id === cardId ? { ...c, is_bookmarked: !c.is_bookmarked } : c)));
  }

  function shuffleCards() {
    setCards((prev) => [...prev].sort(() => Math.random() - 0.5));
    setIndex(0);
    setFlipped(false);
  }

  const currentCard = cards[index];

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold">Smart Flashcards (SM-2 Spaced Repetition)</h1>
            <p className="text-sm text-[var(--muted)]">
              Total Reviews: <strong>{stats.total_reviews}</strong> • Retention: <strong>{stats.retention_pct}%</strong>
            </p>
          </div>
          <form onSubmit={generateDeck} className="flex flex-wrap gap-2">
            <input
              required
              value={genTopic}
              onChange={(e) => setGenTopic(e.target.value)}
              placeholder="Topic for AI deck..."
              className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
            />
            <select value={cardType} onChange={(e) => setCardType(e.target.value)} className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm">
              <option value="qa">Q&A</option>
              <option value="formula">Formula</option>
              <option value="definition">Definition</option>
              <option value="code">Code</option>
            </select>
            <button disabled={busy} className="px-4 py-2 rounded-xl btn-primary text-sm font-semibold flex items-center gap-1.5">
              <Sparkles className="w-4 h-4" /> {busy ? "Creating..." : "AI Deck"}
            </button>
          </form>
        </div>

        <div className="grid lg:grid-cols-12 gap-6">
          <div className="lg:col-span-4 space-y-2">
            {decks.map((d) => (
              <div
                key={d.id}
                onClick={() => setActiveDeckId(d.id)}
                className={`card-surface p-3.5 cursor-pointer ${
                  activeDeckId === d.id ? "border-indigo-500 ring-1 ring-indigo-500/40" : ""
                }`}
              >
                <div className="font-semibold text-sm">{d.title}</div>
                <div className="text-xs text-[var(--muted)] mt-1">
                  {d.total_cards} cards • <span className="text-amber-400">{d.due_cards} due today</span>
                </div>
              </div>
            ))}
          </div>

          <div className="lg:col-span-8 space-y-5">
            {currentCard ? (
              <div className="card-surface p-6 space-y-4">
                <div className="flex items-center justify-between text-xs text-[var(--muted)]">
                  <span>Card {index + 1} of {cards.length} • Next review: {currentCard.next_review_date}</span>
                  <div className="flex items-center gap-2">
                    <button onClick={() => toggleBookmark(currentCard.id)} className="p-1.5 rounded-lg hover:bg-[var(--surface-2)]">
                      <Bookmark className={`w-4 h-4 ${currentCard.is_bookmarked ? "fill-amber-400 text-amber-400" : ""}`} />
                    </button>
                    <button onClick={shuffleCards} className="p-1.5 rounded-lg hover:bg-[var(--surface-2)]">
                      <Shuffle className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                <div
                  onClick={() => setFlipped(!flipped)}
                  className="min-h-[210px] rounded-2xl bg-[var(--surface-2)] border border-[var(--border)] p-6 flex flex-col items-center justify-center text-center cursor-pointer transition hover:border-indigo-500"
                >
                  <span className="text-[10px] uppercase tracking-wider text-indigo-400 mb-2">
                    {flipped ? "Answer (click to flip)" : `${currentCard.card_type} • Question (click to reveal)`}
                  </span>
                  <div className="text-base sm:text-lg font-medium whitespace-pre-wrap">
                    {flipped ? currentCard.back_text : currentCard.front_text}
                  </div>
                </div>

                <div className="grid grid-cols-3 gap-3">
                  <button onClick={() => rateCard("difficult")} className="py-2.5 rounded-xl bg-red-500/15 text-red-400 font-semibold text-sm hover:bg-red-500/25">
                    Difficult (1d)
                  </button>
                  <button onClick={() => rateCard("medium")} className="py-2.5 rounded-xl bg-amber-500/15 text-amber-400 font-semibold text-sm hover:bg-amber-500/25">
                    Medium
                  </button>
                  <button onClick={() => rateCard("easy")} className="py-2.5 rounded-xl bg-emerald-500/15 text-emerald-400 font-semibold text-sm hover:bg-emerald-500/25">
                    Easy
                  </button>
                </div>
              </div>
            ) : (
              <div className="card-surface p-8 text-center text-sm text-[var(--muted)]">
                <Layers className="w-8 h-8 mx-auto mb-2 opacity-60" />
                Create an AI deck or add cards below to start spaced-repetition practice.
              </div>
            )}

            {activeDeckId && (
              <form onSubmit={addManualCard} className="card-surface p-4 grid sm:grid-cols-2 gap-3">
                <input
                  value={newFront}
                  onChange={(e) => setNewFront(e.target.value)}
                  placeholder="Card Front (Question / Formula)"
                  className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
                />
                <input
                  value={newBack}
                  onChange={(e) => setNewBack(e.target.value)}
                  placeholder="Card Back (Answer)"
                  className="px-3 py-2 rounded-xl bg-[var(--surface-2)] border border-[var(--border)] text-sm"
                />
                <button className="sm:col-span-2 py-2 rounded-xl btn-secondary text-xs font-semibold flex items-center justify-center gap-1">
                  <Plus className="w-3.5 h-3.5" /> Add Card Manually to Deck
                </button>
              </form>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
