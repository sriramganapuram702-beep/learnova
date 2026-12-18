"use client";

import React from "react";

function renderInline(text: string): React.ReactNode[] {
  // Split inline code, bold, and italic safely without dangerouslySetInnerHTML
  const tokens = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return tokens.map((tok, i) => {
    if (tok.startsWith("`") && tok.endsWith("`") && tok.length >= 2) {
      return (
        <code key={i} className="px-1.5 py-0.5 rounded bg-black/20 dark:bg-white/10 font-mono text-[0.85em]">
          {tok.slice(1, -1)}
        </code>
      );
    }
    if (tok.startsWith("**") && tok.endsWith("**") && tok.length >= 4) {
      return <strong key={i} className="font-semibold">{tok.slice(2, -2)}</strong>;
    }
    return <React.Fragment key={i}>{tok}</React.Fragment>;
  });
}

export function MarkdownView({ content }: { content: string }) {
  if (!content) return null;

  const blocks = content.split(/(```[\s\S]*?```)/g);

  return (
    <div className="space-y-2.5 text-sm leading-relaxed">
      {blocks.map((block, bIdx) => {
        if (block.startsWith("```") && block.endsWith("```")) {
          const inner = block.slice(3, -3);
          const nl = inner.indexOf("\n");
          const lang = nl >= 0 ? inner.slice(0, nl).trim() : "";
          const code = nl >= 0 ? inner.slice(nl + 1) : inner;
          return (
            <div key={bIdx} className="rounded-xl overflow-hidden border border-slate-800 bg-slate-950 text-slate-100 my-2">
              {lang && (
                <div className="px-3 py-1 text-[10px] uppercase tracking-wider text-slate-400 border-b border-slate-800 flex justify-between">
                  <span>{lang}</span>
                  <button
                    type="button"
                    onClick={() => navigator.clipboard.writeText(code)}
                    className="hover:text-white"
                  >
                    Copy
                  </button>
                </div>
              )}
              <pre className="p-3 text-xs font-mono overflow-x-auto">{code}</pre>
            </div>
          );
        }

        const lines = block.split("\n");
        return (
          <div key={bIdx} className="space-y-1.5">
            {lines.map((line, lIdx) => {
              const trimmed = line.trim();
              if (!trimmed) return <div key={lIdx} className="h-1" />;
              if (trimmed.startsWith("### ")) {
                return <h4 key={lIdx} className="font-bold text-sm pt-1 text-indigo-400">{renderInline(trimmed.slice(4))}</h4>;
              }
              if (trimmed.startsWith("## ")) {
                return <h3 key={lIdx} className="font-bold text-base pt-1.5">{renderInline(trimmed.slice(3))}</h3>;
              }
              if (trimmed.startsWith("# ")) {
                return <h2 key={lIdx} className="font-bold text-lg pt-2">{renderInline(trimmed.slice(2))}</h2>;
              }
              if (trimmed.startsWith("- ") || trimmed.startsWith("* ") || trimmed.startsWith("• ")) {
                return (
                  <div key={lIdx} className="flex gap-2 pl-2">
                    <span className="text-indigo-400">•</span>
                    <div className="flex-1">{renderInline(trimmed.slice(2))}</div>
                  </div>
                );
              }
              if (/^\d+\.\s/.test(trimmed)) {
                const match = trimmed.match(/^(\d+\.)\s(.*)$/);
                if (match) {
                  return (
                    <div key={lIdx} className="flex gap-2 pl-2">
                      <span className="text-indigo-400 font-semibold">{match[1]}</span>
                      <div className="flex-1">{renderInline(match[2])}</div>
                    </div>
                  );
                }
              }
              return <p key={lIdx}>{renderInline(line)}</p>;
            })}
          </div>
        );
      })}
    </div>
  );
}
