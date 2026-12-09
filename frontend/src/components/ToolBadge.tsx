"use client";

import Link from "next/link";
import { ArrowUpRight, CheckCircle2, FileSearch, ListChecks } from "lucide-react";

import { useLanguage } from "@/lib/i18n";
import type { ToolAction } from "@/types";

export function ToolBadge({ action }: { action: ToolAction }) {
  const { t } = useLanguage();

  if (action.tool === "create_nippou") {
    return (
      <Link
        href="/nippou"
        className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 transition hover:bg-emerald-100"
      >
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
        <span>{t.toolBadge.nippouCreated}</span>
        <ArrowUpRight className="h-3.5 w-3.5" />
      </Link>
    );
  }

  if (action.tool === "create_ticket") {
    return (
      <Link
        href="/tickets"
        className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs font-semibold text-emerald-800 transition hover:bg-emerald-100"
      >
        <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
        <span>{t.toolBadge.ticketCreated}</span>
        <ArrowUpRight className="h-3.5 w-3.5" />
      </Link>
    );
  }

  if (action.tool === "search_internal_docs") {
    const count = typeof action.result?.count === "number" ? action.result.count : 0;
    return (
      <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
        <FileSearch className="h-3.5 w-3.5 text-indigo-600" />
        <span>{t.toolBadge.docsSearched(count)}</span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700">
      <ListChecks className="h-3.5 w-3.5 text-indigo-600" />
      <span>{action.tool}</span>
    </span>
  );
}
