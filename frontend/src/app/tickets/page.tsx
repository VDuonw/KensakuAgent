"use client";

import { ArrowRight, Loader2, Plus, Ticket as TicketIcon, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { createTicketApi, listTicketsApi, updateTicketStatusApi } from "@/lib/api";
import { useLanguage } from "@/lib/i18n";
import type { Department, TicketItem, TicketPriority, TicketStatus, User } from "@/types";

const PRIORITY_BADGE: Record<TicketPriority, string> = {
  HIGH: "bg-red-100 text-red-800 ring-red-200",
  MEDIUM: "bg-amber-100 text-amber-800 ring-amber-200",
  LOW: "bg-slate-100 text-slate-700 ring-slate-200",
};

const STATUS_BADGE: Record<TicketStatus, string> = {
  OPEN: "bg-sky-100 text-sky-800 ring-sky-200",
  IN_PROGRESS: "bg-amber-100 text-amber-800 ring-amber-200",
  RESOLVED: "bg-emerald-100 text-emerald-800 ring-emerald-200",
};

const NEXT_STATUS: Record<TicketStatus, TicketStatus | null> = {
  OPEN: "IN_PROGRESS",
  IN_PROGRESS: "RESOLVED",
  RESOLVED: null,
};

function TicketsView({ user }: { user: User }) {
  const { t } = useLanguage();
  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [statusFilter, setStatusFilter] = useState<TicketStatus | "ALL">("ALL");
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TicketPriority>("MEDIUM");
  const [targetDept, setTargetDept] = useState<Department>("IT");

  const loadTickets = useCallback(
    async (filter: TicketStatus | "ALL") => {
      setLoading(true);
      setError(null);
      try {
        const items = await listTicketsApi(filter);
        setTickets(items);
      } catch (err) {
        setError(err instanceof Error ? err.message : t.tickets.fetchError);
      } finally {
        setLoading(false);
      }
    },
    [t.tickets.fetchError],
  );

  useEffect(() => {
    loadTickets(statusFilter);
  }, [statusFilter, loadTickets]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await createTicketApi({
        title,
        description,
        priority,
        target_department: targetDept,
      });
      setModalOpen(false);
      setTitle("");
      setDescription("");
      setPriority("MEDIUM");
      await loadTickets(statusFilter);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.tickets.createError);
    } finally {
      setSubmitting(false);
    }
  };

  const handleTransition = async (ticketId: string, nextStatus: TicketStatus) => {
    setError(null);
    try {
      const updated = await updateTicketStatusApi(ticketId, nextStatus);
      setTickets((prev) => prev.map((tk) => (tk.id === ticketId ? updated : tk)));
    } catch (err) {
      setError(err instanceof Error ? err.message : t.tickets.updateError);
    }
  };

  const canManageTickets = user.role === "ADMIN" || user.role === "MANAGER";

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t.tickets.title}</h1>
          <p className="text-xs text-slate-500">{t.tickets.subtitle}</p>
        </div>

        <button
          type="button"
          onClick={() => setModalOpen(true)}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700"
        >
          <Plus className="h-4 w-4" />
          <span>{t.tickets.newBtn}</span>
        </button>
      </div>

      <div className="flex flex-wrap gap-2">
        {(["ALL", "OPEN", "IN_PROGRESS", "RESOLVED"] as const).map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => setStatusFilter(st)}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
              statusFilter === st
                ? "bg-indigo-600 text-white"
                : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            {st}
          </button>
        ))}
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <tr>
                <th className="px-4 py-3">{t.tickets.colTitle}</th>
                <th className="px-4 py-3">{t.tickets.colDept}</th>
                <th className="px-4 py-3">{t.tickets.colPriority}</th>
                <th className="px-4 py-3">{t.tickets.colStatus}</th>
                <th className="px-4 py-3 text-right">{t.tickets.colTransition}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading ? (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                    {t.tickets.loading}
                  </td>
                </tr>
              ) : tickets.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-10 text-center text-slate-400">
                    {t.tickets.empty}
                  </td>
                </tr>
              ) : (
                tickets.map((ticket) => {
                  const next = NEXT_STATUS[ticket.status];
                  const canUpdateThis =
                    canManageTickets &&
                    (user.role === "ADMIN" ||
                      ticket.target_department === user.department ||
                      ticket.created_by === user.id);

                  return (
                    <tr key={ticket.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="flex items-start gap-2">
                          <TicketIcon className="mt-0.5 h-4 w-4 shrink-0 text-indigo-600" />
                          <div>
                            <p className="font-semibold text-slate-900">{ticket.title}</p>
                            <p className="mt-0.5 line-clamp-2 text-[11px] text-slate-500">
                              {ticket.description}
                            </p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                          {ticket.target_department}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ${PRIORITY_BADGE[ticket.priority]}`}
                        >
                          {ticket.priority}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ${STATUS_BADGE[ticket.status]}`}
                        >
                          {ticket.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        {canUpdateThis && next ? (
                          <button
                            type="button"
                            onClick={() => handleTransition(ticket.id, next)}
                            className="inline-flex items-center gap-1 rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100"
                          >
                            <span>{next}</span>
                            <ArrowRight className="h-3 w-3" />
                          </button>
                        ) : (
                          <span className="text-[11px] text-slate-400">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Create Ticket Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-base font-bold text-slate-900">{t.tickets.modalTitle}</h2>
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
                  {t.tickets.titleLabel}
                </label>
                <input
                  type="text"
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder={t.tickets.titlePlaceholder}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    {t.tickets.deptLabel}
                  </label>
                  <select
                    value={targetDept}
                    onChange={(e) => setTargetDept(e.target.value as Department)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
                  >
                    <option value="IT">IT</option>
                    <option value="HR">HR</option>
                    <option value="SALES">SALES</option>
                    <option value="GENERAL">GENERAL</option>
                  </select>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    {t.tickets.priorityLabel}
                  </label>
                  <select
                    value={priority}
                    onChange={(e) => setPriority(e.target.value as TicketPriority)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm outline-none focus:border-indigo-500"
                  >
                    <option value="LOW">LOW</option>
                    <option value="MEDIUM">MEDIUM</option>
                    <option value="HIGH">HIGH</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-700">
                  {t.tickets.descLabel}
                </label>
                <textarea
                  rows={3}
                  required
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder={t.tickets.descPlaceholder}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
                />
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setModalOpen(false)}
                  className="rounded-lg border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  {t.tickets.cancel}
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {submitting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                  <span>{t.tickets.create}</span>
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

export default function TicketsPage() {
  return <AppShell>{(user) => <TicketsView user={user} />}</AppShell>;
}
