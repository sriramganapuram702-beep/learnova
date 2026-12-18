"use client";

import React, { useEffect, useId, useRef, useState } from "react";
import { Download } from "lucide-react";

export function MermaidDiagram({ code, title }: { code: string; title?: string }) {
  const uid = useId().replace(/:/g, "");
  const containerRef = useRef<HTMLDivElement>(null);
  const [svgMarkup, setSvgMarkup] = useState<string>("");
  const [renderErr, setRenderErr] = useState<string>("");

  useEffect(() => {
    let cancelled = false;
    async function render() {
      if (!code?.trim()) return;
      try {
        setRenderErr("");
        const mermaid = (await import("mermaid")).default;
        mermaid.initialize({
          startOnLoad: false,
          theme: document.documentElement.classList.contains("dark") ? "dark" : "default",
          securityLevel: "strict",
        });
        const cleanCode = code.replace(/^```(?:mermaid)?\s*|\s*```$/gm, "").trim();
        const { svg } = await mermaid.render(`wb-${uid}-${Date.now()}`, cleanCode);
        if (!cancelled) setSvgMarkup(svg);
      } catch (e) {
        if (!cancelled) {
          setSvgMarkup("");
          setRenderErr((e as Error).message || "Unable to render diagram syntax.");
        }
      }
    }
    render();
    return () => {
      cancelled = true;
    };
  }, [code, uid]);

  function downloadSvg() {
    if (!svgMarkup) return;
    const blob = new Blob([svgMarkup], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${(title || "learnova-whiteboard").toLowerCase().replace(/[^a-z0-9]+/g, "-")}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  }

  function downloadPng() {
    if (!svgMarkup) return;
    const svgBlob = new Blob([svgMarkup], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(svgBlob);
    const img = new Image();
    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(800, img.width * 2);
      canvas.height = Math.max(500, img.height * 2);
      const ctx = canvas.getContext("2d");
      if (ctx) {
        ctx.fillStyle = "#0f172a";
        ctx.fillRect(0, 0, canvas.width, canvas.height);
        ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
        canvas.toBlob((pngBlob) => {
          if (!pngBlob) return;
          const pngUrl = URL.createObjectURL(pngBlob);
          const a = document.createElement("a");
          a.href = pngUrl;
          a.download = `${(title || "learnova-whiteboard").toLowerCase().replace(/[^a-z0-9]+/g, "-")}.png`;
          a.click();
          URL.revokeObjectURL(pngUrl);
        });
      }
      URL.revokeObjectURL(url);
    };
    img.src = url;
  }

  return (
    <div className="space-y-3">
      {svgMarkup && (
        <div className="flex flex-wrap gap-2 justify-end">
          <button type="button" onClick={downloadSvg} className="px-3 py-1.5 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1">
            <Download className="w-3.5 h-3.5" /> Export SVG
          </button>
          <button type="button" onClick={downloadPng} className="px-3 py-1.5 rounded-xl btn-secondary text-xs font-semibold flex items-center gap-1">
            <Download className="w-3.5 h-3.5" /> Export PNG
          </button>
          <button type="button" onClick={() => window.print()} className="px-3 py-1.5 rounded-xl btn-secondary text-xs font-semibold">
            Print / PDF
          </button>
        </div>
      )}
      {svgMarkup ? (
        <div
          ref={containerRef}
          className="p-4 rounded-xl bg-slate-950/90 border border-[var(--border)] overflow-x-auto flex justify-center"
          dangerouslySetInnerHTML={{ __html: svgMarkup }}
        />
      ) : (
        <div className="p-4 rounded-xl bg-slate-950 text-slate-200 border border-slate-800 text-xs font-mono whitespace-pre-wrap">
          {renderErr && <div className="text-amber-400 mb-2">Diagram syntax note: {renderErr}</div>}
          {code}
        </div>
      )}
    </div>
  );
}
