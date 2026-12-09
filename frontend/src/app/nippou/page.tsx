"use client";

import { Calendar, ClipboardList, Loader2, Plus, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { createNippouApi, listNippouApi } from "@/lib/api";
import { useLanguage } from "@/lib/i18n";
import type { NippouReport, User } from "@/types";

function NippouView({ user }: { user: User }) {
  const { t } = useLanguage();
  const [reports, setReports] = useState<NippouReport[]>([]);
  const [dateFilter, setDateFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [reportDate, setReportDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [doneTasks, setDoneTasks] = useState("");
  const [issues, setIssues] = useState("");
  const [nextPlan, setNextPlan] = useState("");

  const loadReports = useCallback(
    async (selectedDate?: string) => {
      setLoading(true);
      setError(null);
      try {
        const items = await listNippouApi(selectedDate || undefined);
        setReports(items);
      } catch (err) {
        setError(err instanceof Error ? err.message : t.nippou.fetchError);
      } finally {
        setLoading(false);
      }
    },
    [t.nippou.fetchError],
  );

  useEffect(() => {
    loadReports(dateFilter);
  }, [dateFilter, loadReports]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await createNippouApi({
        done_tasks: doneTasks,
        issues,
        next_plan: nextPlan,
        report_date: reportDate || undefined,
      });
      setModalOpen(false);
      setDoneTasks("");
      setIssues("");
      setNextPlan("");
      await loadReports(dateFilter);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.nippou.createError);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t.nippou.title}</h1>
          <p className="text-xs text-slate-500">
            {t.nippou.visibility}:{" "}
            {user.role === "ADMIN"
              ? t.nippou.visAdmin
              : user.role === "MANAGER"
                ? t.nippou.visManager(user.department)
                : t.nippou.visStaff}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5">
            <Calendar className="h-3.5 w-3.5 text-slate-400" />
            <input
              type="date"
              value={dateFilter}
              onChange={(e) => setDateFilter(e.target.value)}
              className="text-xs text-slate-700 outline-none"
              aria-label="Filter by date"
            />
            {dateFilter && (
              <button
                type="button"
                onClick={() => setDateFilter("")}
                className="text-[11px] font-medium text-indigo-600 hover:underline"
              >
                {t.nippou.clear}
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={() => setModalOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            <span>{t.nippou.newBtn}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {loading ? (
        <div className="flex justify-center py-12 text-slate-400">
          <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
        </div>
      ) : reports.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <ClipboardList className="mx-auto mb-2 h-8 w-8 text-slate-300" />
          <p className="text-sm font-semibold text-slate-700">{t.nippou.emptyTitle}</p>
          <p className="mt-1 text-xs text-slate-500">{t.nippou.emptySubtitle}</p>
        </div>
      ) : (
        <div className="space-y-4">
          {reports.map((rep) => (
            <article
              key={rep.id}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <div className="mb-3 flex items-center justify-between border-b border-slate-100 pb-2.5">
                <span className="inline-flex items-center gap-1.5 rounded-md bg-indigo-50 px-2.5 py-1 text-xs font-bold text-indigo-700">
                  <Calendar className="h-3.5 w-3.5" />
                  {rep.report_date}
                </span>
                <span className="font-mono text-[11px] text-slate-400">
                  ID: {rep.id.slice(0, 8)}
                </span>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
                <div>
                  <h3 className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                    {t.nippou.doneTasks}
                  </h3>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{rep.done_tasks}</p>
                </div>
                <div>
                  <h3 className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                    {t.nippou.issues}
                  </h3>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-slate-700">
                    {rep.issues || t.nippou.none}
                  </p>
                </div>
                <div>
                  <h3 className="text-[11px] font-bold uppercase tracking-wide text-slate-500">
                    {t.nippou.nextPlan}
                  </h3>
                  <p className="mt-1 whitespace-pre-wrap text-sm text-slate-800">{rep.next_plan}</p>
                </div>
              </div>
            </article>
          ))}
        </div>
      )}

      {/* Manual Create Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">{t.nippou.modalTitle}</h2>
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="rounded p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  {t.nippou.dateLabel}
                </label>
                <input
                  type="date"
                  required
                  value={reportDate}
                  onChange={(e) => setReportDate(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  {t.nippou.doneLabel}
                </label>
                <textarea
                  rows={3}
                  required
                  value={doneTasks}
                  onChange={(e) => setDoneTasks(e.target.value)}
                  placeholder={t.nippou.donePlaceholder}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  {t.nippou.issuesLabel}
                </label>
                <textarea
                  rows={2}
                  value={issues}
                  onChange={(e) => setIssues(e.target.value)}
                  placeholder={t.nippou.issuesPlaceholder}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  {t.nippou.nextLabel}
                </label>
                <textarea
                  rows={2}
                  required
                  value={nextPlan}
                  onChange={(e) => setNextPlan(e.target.value)}
                  placeholder={t.nippou.nextPlaceholder}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  {t.nippou.cancel}
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  <span>{t.nippou.submit}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default function NippouPage() {
  return <AppShell>{(user) => <NippouView user={user} />}</AppShell>;
}
