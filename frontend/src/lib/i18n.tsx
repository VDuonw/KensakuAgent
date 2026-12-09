"use client";

import { Globe } from "lucide-react";
import { createContext, useContext, useEffect, useState } from "react";

export type Locale = "ja" | "en";

const STORAGE_KEY = "kensaku_locale";

const TRANSLATIONS = {
  ja: {
    brandSubtitle: "社内ナレッジ検索AI",
    brandFull: "社内ナレッジ検索・業務AIエージェント",
    nav: {
      chat: "ナレッジ検索チャット",
      documents: "資料管理",
      nippou: "日報管理",
      tickets: "チケット",
      logout: "ログアウト",
      openNav: "ナビゲーションを開く",
      closeNav: "ナビゲーションを閉じる",
    },
    login: {
      email: "メールアドレス",
      password: "パスワード",
      signIn: "ログイン",
      failed: "ログインに失敗しました",
      demoHeader: "デモアカウント入力 (RBAC確認用)",
      adminLabel: "Admin (全権限)",
      itLabel: "IT Staff - 田中",
      hrLabel: "HR Staff - 佐藤",
    },
    chat: {
      newChat: "新しいチャット",
      noSessions: "履歴がありません",
      deleteSession: "チャット履歴を削除",
      headerTitle: "社内ナレッジ検索・業務AIチャット",
      accessScope: "閲覧権限スコープ",
      allDepartmentsAdmin: "全社 (ADMIN)",
      citationsBtn: "引用",
      emptyTitle: "社内規程の検索や日報・チケット作成をお手伝いします",
      emptySubtitle: "社内ガイドラインの質問、日報作成、チケット起票をチャットで実行できます。",
      viewCitations: (n: number) => `引用元を表示 (${n}件)`,
      placeholder: "社内規程の質問、日報作成、チケット起票を入力... (Enterで送信 / Shift+Enterで改行)",
      send: "送信",
      thinking: "回答を生成中...",
      loadHistoryError: "履歴の取得に失敗しました",
      deleteError: "削除に失敗しました",
      sendError: "チャット送信に失敗しました",
      quickPrompts: [
        {
          label: "規程検索",
          prompt: "リモートワークの規定と在宅勤務手当を教えてください。",
        },
        {
          label: "日報自動作成",
          prompt:
            "今日は社内RAG検索APIの実装と単体テストを完了しました。明日はフロントエンド連携を行う予定です。日報を作成してください。",
        },
        {
          label: "権限分離テスト (HR)",
          prompt: "G3グレードの理論年収レンジと賞与評価係数を教えてください。",
        },
      ],
    },
    citations: {
      title: (n: number) => `引用元 (${n})`,
      close: "引用パネルを閉じる",
      emptyTitle: "参照された資料はまだありません",
      emptySubtitle: "エージェントが社内文書を検索すると、ここに引用元が表示されます。",
      rrfScore: "RRFスコア",
    },
    toolBadge: {
      nippouCreated: "日報を作成しました",
      ticketCreated: "チケットを起票しました",
      docsSearched: (n: number) => `社内文書検索 (${n}件)`,
    },
    documents: {
      title: "資料管理",
      subtitle:
        "PDF / Word (.docx) / Excel (.xlsx) / Markdown / TXT をアップロードして部署スコープ付きでRAGインデックス化します",
      refresh: "更新",
      uploadTitle: "新規資料アップロード",
      fileLabel: "ファイル (.pdf, .docx, .xlsx, .md, .txt / 最大10MB)",
      titleLabel: "タイトル (任意)",
      titlePlaceholder: "例: 情報セキュリティ規程",
      scopeLabel: "公開範囲",
      uploadBtn: "アップロードして解析",
      colTitle: "タイトル",
      colType: "形式",
      colScope: "部署スコープ",
      colStatus: "状態",
      colChunks: "チャンク数",
      colAction: "操作",
      loading: "読み込み中...",
      empty: "ドキュメントがありません",
      delete: "削除",
      fetchError: "資料の取得に失敗しました",
      uploadError: "アップロードに失敗しました",
      deleteError: "削除に失敗しました",
    },
    nippou: {
      title: "日報管理",
      visibility: "表示範囲",
      visAdmin: "全社員 (ADMIN)",
      visManager: (dept: string) => `${dept}部署 (MANAGER)`,
      visStaff: "自分の日報のみ (STAFF)",
      clear: "クリア",
      newBtn: "日報を作成",
      emptyTitle: "日報がまだ登録されていません",
      emptySubtitle: "AIチャットで「日報を作成して」と依頼するか、右上のボタンから作成できます。",
      doneTasks: "完了した業務",
      issues: "課題・所感",
      none: "特になし",
      nextPlan: "明日の予定",
      modalTitle: "日報を作成",
      dateLabel: "日付",
      doneLabel: "本日の実施事項",
      donePlaceholder: "例: Hybrid RAG検索の結合テストを実施",
      issuesLabel: "課題・相談事項",
      issuesPlaceholder: "例: 特になし",
      nextLabel: "明日の予定",
      nextPlaceholder: "例: 評価スクリプトのベンチマーク実行",
      cancel: "キャンセル",
      submit: "登録",
      fetchError: "日報の取得に失敗しました",
      createError: "日報の作成に失敗しました",
    },
    tickets: {
      title: "社内チケット",
      subtitle: "IT・HR等への社内申請・障害報告と対応ステータス管理",
      newBtn: "新規チケット",
      colTitle: "件名・詳細",
      colDept: "担当部署",
      colPriority: "優先度",
      colStatus: "状態",
      colTransition: "ステータス更新",
      loading: "読み込み中...",
      empty: "チケットがありません",
      modalTitle: "新規チケット作成",
      titleLabel: "件名",
      titlePlaceholder: "例: [IT-VPN] 新規PC向けVPN証明書発行",
      deptLabel: "担当部署",
      priorityLabel: "優先度",
      descLabel: "詳細",
      descPlaceholder: "申請内容や発生している事象の詳細を記入してください。",
      cancel: "キャンセル",
      create: "起票",
      fetchError: "チケットの取得に失敗しました",
      createError: "チケットの作成に失敗しました",
      updateError: "ステータス更新に失敗しました",
    },
  },
  en: {
    brandSubtitle: "Enterprise Knowledge AI",
    brandFull: "Enterprise Knowledge Search & Business AI Agent",
    nav: {
      chat: "AI Knowledge Chat",
      documents: "Documents",
      nippou: "Daily Reports (Nippou)",
      tickets: "Support Tickets",
      logout: "Sign Out",
      openNav: "Open navigation",
      closeNav: "Close navigation",
    },
    login: {
      email: "Email",
      password: "Password",
      signIn: "Sign In",
      failed: "Login failed",
      demoHeader: "Quick Demo Fill (RBAC Testing)",
      adminLabel: "Admin (Full Access)",
      itLabel: "IT Staff - Tanaka",
      hrLabel: "HR Staff - Sato",
    },
    chat: {
      newChat: "New Chat",
      noSessions: "No sessions yet",
      deleteSession: "Delete session",
      headerTitle: "Knowledge & Agent Chat",
      accessScope: "Access Scope",
      allDepartmentsAdmin: "All Departments (ADMIN)",
      citationsBtn: "Citations",
      emptyTitle: "Search internal policies, log daily reports, or open tickets",
      emptySubtitle:
        "Ask about company guidelines, generate a Nippou daily report, or submit a support ticket.",
      viewCitations: (n: number) => `View ${n} Citations`,
      placeholder:
        "Ask about company policies, create a Nippou report, or open a ticket... (Enter to send / Shift+Enter for newline)",
      send: "Send",
      thinking: "Thinking...",
      loadHistoryError: "Failed to load chat history",
      deleteError: "Failed to delete session",
      sendError: "Failed to send message",
      quickPrompts: [
        {
          label: "Policy Search",
          prompt: "What are the remote work rules and telework allowance?",
        },
        {
          label: "Auto Nippou",
          prompt:
            "Today I completed the internal RAG search API and unit tests. Tomorrow I plan to integrate the frontend. Please create my daily report (Nippou).",
        },
        {
          label: "RBAC Test (HR)",
          prompt: "What is the annual salary range and bonus multiplier for Grade G3?",
        },
      ],
    },
    citations: {
      title: (n: number) => `Citations (${n})`,
      close: "Close citations",
      emptyTitle: "No citations yet",
      emptySubtitle: "Citations will appear here when the agent retrieves internal documents.",
      rrfScore: "RRF Score",
    },
    toolBadge: {
      nippouCreated: "Nippou Created",
      ticketCreated: "Ticket Created",
      docsSearched: (n: number) => `Docs Searched (${n})`,
    },
    documents: {
      title: "Documents",
      subtitle:
        "Upload PDF / Word (.docx) / Excel (.xlsx) / Markdown / TXT files for department-scoped RAG indexing",
      refresh: "Refresh",
      uploadTitle: "Upload Document",
      fileLabel: "File (.pdf, .docx, .xlsx, .md, .txt / max 10MB)",
      titleLabel: "Title (Optional)",
      titlePlaceholder: "e.g. Information Security Policy",
      scopeLabel: "Department Scope",
      uploadBtn: "Upload & Index",
      colTitle: "Title",
      colType: "Type",
      colScope: "Scope",
      colStatus: "Status",
      colChunks: "Chunks",
      colAction: "Action",
      loading: "Loading...",
      empty: "No documents found",
      delete: "Delete",
      fetchError: "Failed to load documents",
      uploadError: "Failed to upload document",
      deleteError: "Failed to delete document",
    },
    nippou: {
      title: "Nippou Daily Reports",
      visibility: "Visibility",
      visAdmin: "All Employees (ADMIN)",
      visManager: (dept: string) => `${dept} Department (MANAGER)`,
      visStaff: "My Reports Only (STAFF)",
      clear: "Clear",
      newBtn: "New Nippou",
      emptyTitle: "No daily reports yet",
      emptySubtitle:
        'Ask AI Chat to "create my daily report" or click the button above to create one.',
      doneTasks: "Done Tasks",
      issues: "Issues / Notes",
      none: "None",
      nextPlan: "Next Plan",
      modalTitle: "Create Nippou",
      dateLabel: "Report Date",
      doneLabel: "Completed Today",
      donePlaceholder: "e.g. Completed Hybrid RAG integration tests",
      issuesLabel: "Issues / Blockers",
      issuesPlaceholder: "e.g. None",
      nextLabel: "Next Working Day Plan",
      nextPlaceholder: "e.g. Run RAG evaluation benchmark",
      cancel: "Cancel",
      submit: "Submit",
      fetchError: "Failed to load daily reports",
      createError: "Failed to create daily report",
    },
    tickets: {
      title: "Support Tickets",
      subtitle: "Submit internal IT/HR requests or incident reports and track status",
      newBtn: "New Ticket",
      colTitle: "Title & Description",
      colDept: "Department",
      colPriority: "Priority",
      colStatus: "Status",
      colTransition: "Status Action",
      loading: "Loading...",
      empty: "No tickets found",
      modalTitle: "Create Ticket",
      titleLabel: "Title",
      titlePlaceholder: "e.g. [IT-VPN] Issue VPN certificate for new laptop",
      deptLabel: "Target Department",
      priorityLabel: "Priority",
      descLabel: "Description",
      descPlaceholder: "Provide details about your request or issue.",
      cancel: "Cancel",
      create: "Create",
      fetchError: "Failed to load tickets",
      createError: "Failed to create ticket",
      updateError: "Failed to update ticket status",
    },
  },
} as const;

export type Dictionary = (typeof TRANSLATIONS)[Locale];

interface LanguageContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  toggleLocale: () => void;
  t: Dictionary;
}

const LanguageContext = createContext<LanguageContextValue | null>(null);

export function LanguageProvider({ children }: { children: React.ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("ja");

  useEffect(() => {
    const saved = window.localStorage.getItem(STORAGE_KEY);
    if (saved === "ja" || saved === "en") {
      setLocaleState(saved);
      document.documentElement.lang = saved;
    }
  }, []);

  const setLocale = (next: Locale) => {
    setLocaleState(next);
    window.localStorage.setItem(STORAGE_KEY, next);
    document.documentElement.lang = next;
  };

  const toggleLocale = () => setLocale(locale === "ja" ? "en" : "ja");

  return (
    <LanguageContext.Provider
      value={{ locale, setLocale, toggleLocale, t: TRANSLATIONS[locale] }}
    >
      {children}
    </LanguageContext.Provider>
  );
}

export function useLanguage(): LanguageContextValue {
  const ctx = useContext(LanguageContext);
  if (!ctx) {
    throw new Error("useLanguage must be used within LanguageProvider");
  }
  return ctx;
}

export function LanguageToggle({ variant = "light" }: { variant?: "light" | "dark" }) {
  const { locale, toggleLocale } = useLanguage();
  const styles =
    variant === "dark"
      ? "border-slate-700 text-slate-300 hover:bg-slate-800 hover:text-white"
      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50";

  return (
    <button
      type="button"
      onClick={toggleLocale}
      aria-label={locale === "ja" ? "Switch to English" : "日本語に切り替え"}
      className={`inline-flex items-center justify-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition-colors ${styles}`}
    >
      <Globe className="h-3.5 w-3.5" />
      <span>{locale === "ja" ? "EN" : "日本語"}</span>
    </button>
  );
}
