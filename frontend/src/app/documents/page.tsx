"use client";

import { FileText, Loader2, RefreshCw, Trash2, Upload } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { deleteDocumentApi, listDocumentsApi, uploadDocumentApi } from "@/lib/api";
import { useLanguage } from "@/lib/i18n";
import type { DepartmentScope, DocumentItem, DocumentStatus, User } from "@/types";

const STATUS_BADGE: Record<DocumentStatus, string> = {
  INDEXED: "bg-emerald-100 text-emerald-800 ring-emerald-200",
  PENDING: "bg-amber-100 text-amber-800 ring-amber-200",
  FAILED: "bg-red-100 text-red-800 ring-red-200",
};

function DocumentsView({ user }: { user: User }) {
  const { t } = useLanguage();
  const defaultScope: DepartmentScope =
    user.role === "ADMIN"
      ? "ALL"
      : user.department === "IT" || user.department === "HR" || user.department === "SALES"
        ? user.department
        : "ALL";

  const [docs, setDocs] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [scope, setScope] = useState<DepartmentScope>(defaultScope);
  const [error, setError] = useState<string | null>(null);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const items = await listDocumentsApi();
      setDocs(items);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.documents.fetchError);
    } finally {
      setLoading(false);
    }
  }, [t.documents.fetchError]);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      return;
    }
    setUploading(true);
    setError(null);
    try {
      await uploadDocumentApi({ file, departmentScope: scope, title });
      setFile(null);
      setTitle("");
      await loadDocs();
    } catch (err) {
      setError(err instanceof Error ? err.message : t.documents.uploadError);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (docId: string) => {
    setError(null);
    try {
      await deleteDocumentApi(docId);
      setDocs((prev) => prev.filter((d) => d.id !== docId));
    } catch (err) {
      setError(err instanceof Error ? err.message : t.documents.deleteError);
    }
  };

  const availableScopes: DepartmentScope[] =
    user.role === "ADMIN"
      ? ["ALL", "IT", "HR", "SALES"]
      : user.department === "IT" || user.department === "HR" || user.department === "SALES"
        ? [user.department]
        : [];

  return (
    <div className="mx-auto max-w-6xl space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-slate-900">{t.documents.title}</h1>
          <p className="text-xs text-slate-500">{t.documents.subtitle}</p>
        </div>
        <button
          type="button"
          onClick={loadDocs}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>{t.documents.refresh}</span>
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Upload Form */}
      <form
        onSubmit={handleUpload}
        className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <h2 className="mb-4 flex items-center gap-2 text-sm font-bold text-slate-900">
          <Upload className="h-4 w-4 text-indigo-600" />
          <span>{t.documents.uploadTitle}</span>
        </h2>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              {t.documents.fileLabel}
            </label>
            <input
              type="file"
              accept=".pdf,.md,.txt,.docx,.xlsx"
              required
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="w-full rounded-lg border border-slate-300 bg-slate-50 px-3 py-1.5 text-xs text-slate-700 file:mr-3 file:rounded-md file:border-0 file:bg-indigo-600 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-white hover:file:bg-indigo-700"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              {t.documents.titleLabel}
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder={t.documents.titlePlaceholder}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-xs outline-none focus:border-indigo-500"
            />
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              {t.documents.scopeLabel}
            </label>
            <select
              value={scope}
              onChange={(e) => setScope(e.target.value as DepartmentScope)}
              disabled={availableScopes.length <= 1}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs outline-none focus:border-indigo-500 disabled:bg-slate-100"
            >
              {(availableScopes.length > 0 ? availableScopes : ["ALL"]).map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="mt-4 flex justify-end">
          <button
            type="submit"
            disabled={uploading || !file || availableScopes.length === 0}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
          >
            {uploading ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : (
              <Upload className="h-4 w-4" />
            )}
            <span>{t.documents.uploadBtn}</span>
          </button>
        </div>
      </form>

      {/* Documents Table */}
      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <tr>
                <th className="px-4 py-3">{t.documents.colTitle}</th>
                <th className="px-4 py-3">{t.documents.colType}</th>
                <th className="px-4 py-3">{t.documents.colScope}</th>
                <th className="px-4 py-3">{t.documents.colStatus}</th>
                <th className="px-4 py-3">{t.documents.colChunks}</th>
                <th className="px-4 py-3 text-right">{t.documents.colAction}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {loading && docs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                    {t.documents.loading}
                  </td>
                </tr>
              ) : docs.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-slate-400">
                    {t.documents.empty}
                  </td>
                </tr>
              ) : (
                docs.map((doc) => {
                  const canDelete = user.role === "ADMIN" || doc.uploaded_by === user.id;
                  return (
                    <tr key={doc.id} className="hover:bg-slate-50/70">
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <FileText className="h-4 w-4 shrink-0 text-indigo-600" />
                          <div>
                            <p className="font-semibold text-slate-900">{doc.title}</p>
                            <p className="text-[11px] text-slate-400">{doc.filename}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3 uppercase text-slate-600">{doc.file_type}</td>
                      <td className="px-4 py-3">
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-semibold text-slate-700">
                          {doc.department_scope}
                        </span>
                      </td>
                      <td className="px-4 py-3">
                        <span
                          title={doc.error_message ?? undefined}
                          className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ${STATUS_BADGE[doc.status]}`}
                        >
                          {doc.status}
                        </span>
                      </td>
                      <td className="px-4 py-3 font-mono text-slate-700">{doc.chunk_count}</td>
                      <td className="px-4 py-3 text-right">
                        {canDelete && (
                          <button
                            type="button"
                            onClick={() => handleDelete(doc.id)}
                            className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-red-600 hover:bg-red-50"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            <span>{t.documents.delete}</span>
                          </button>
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
    </div>
  );
}

export default function DocumentsPage() {
  return <AppShell>{(user) => <DocumentsView user={user} />}</AppShell>;
}
