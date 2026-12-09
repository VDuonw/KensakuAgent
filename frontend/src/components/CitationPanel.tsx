"use client";

import { BookOpen, FileText, X } from "lucide-react";
import { useState } from "react";

import { useLanguage } from "@/lib/i18n";
import type { Citation } from "@/types";

interface CitationPanelProps {
  citations: Citation[];
  onCloseMobile?: () => void;
}

export function CitationPanel({ citations, onCloseMobile }: CitationPanelProps) {
  const { t } = useLanguage();
  const [selectedIdx, setSelectedIdx] = useState<number>(0);

  return (
    <div className="flex h-full flex-col border-l border-slate-200 bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3">
        <div className="flex items-center gap-2">
          <BookOpen className="h-4 w-4 text-indigo-600" />
          <h2 className="text-sm font-bold text-slate-900">
            {t.citations.title(citations.length)}
          </h2>
        </div>
        {onCloseMobile && (
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded p-1 text-slate-500 hover:bg-slate-100 xl:hidden"
            aria-label={t.citations.close}
          >
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-4">
        {citations.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 p-6 text-center">
            <FileText className="mx-auto mb-2 h-6 w-6 text-slate-400" />
            <p className="text-xs font-medium text-slate-600">{t.citations.emptyTitle}</p>
            <p className="mt-1 text-[11px] text-slate-400">{t.citations.emptySubtitle}</p>
          </div>
        ) : (
          citations.map((cit, idx) => {
            const isSelected = idx === selectedIdx;
            return (
              <button
                key={`${cit.document_id}-${cit.page_number}-${idx}`}
                type="button"
                onClick={() => setSelectedIdx(idx)}
                className={`w-full rounded-xl border p-3.5 text-left transition ${
                  isSelected
                    ? "border-indigo-400 bg-indigo-50/40 shadow-sm"
                    : "border-slate-200 bg-white hover:border-slate-300 hover:bg-slate-50"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-xs font-bold text-slate-900">{cit.document_title}</p>
                  <span className="shrink-0 rounded bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700">
                    p.{cit.page_number}
                  </span>
                </div>
                <p className="mt-1 text-[11px] font-medium text-slate-500">
                  {t.citations.rrfScore}: {cit.score.toFixed(4)}
                </p>
                <p
                  className={`mt-2 rounded-lg bg-amber-50/70 p-2 text-xs leading-relaxed text-slate-700 ring-1 ring-amber-200/70 ${
                    isSelected ? "" : "line-clamp-4"
                  }`}
                >
                  {cit.snippet}
                </p>
              </button>
            );
          })
        )}
      </div>
    </div>
  );
}
