"use client";

import {
  BookOpen,
  Bot,
  Loader2,
  MessageSquarePlus,
  Send,
  Sparkles,
  Trash2,
  User as UserIcon,
} from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { CitationPanel } from "@/components/CitationPanel";
import { MarkdownText } from "@/components/MarkdownText";
import { ToolBadge } from "@/components/ToolBadge";
import {
  deleteChatSessionApi,
  listChatSessionsApi,
  listSessionMessagesApi,
} from "@/lib/api";
import { useLanguage } from "@/lib/i18n";
import { streamChat } from "@/lib/sse";
import type { ChatMessage, ChatSession, Citation, ToolAction, User } from "@/types";

function ChatWorkspace({ user }: { user: User }) {
  const { t } = useLanguage();
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeCitations, setActiveCitations] = useState<Citation[]>([]);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [mobileCitationsOpen, setMobileCitationsOpen] = useState(false);

  const bottomRef = useRef<HTMLDivElement>(null);

  const loadSessions = useCallback(async () => {
    try {
      const list = await listChatSessionsApi();
      setSessions(list);
    } catch {
      // handled gracefully
    }
  }, []);

  useEffect(() => {
    loadSessions();
  }, [loadSessions]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, statusMessage]);

  const handleSelectSession = async (sessionId: string) => {
    setActiveSessionId(sessionId);
    setError(null);
    try {
      const msgs = await listSessionMessagesApi(sessionId);
      setMessages(msgs);
      const lastWithCitations = [...msgs].reverse().find((m) => m.citations.length > 0);
      setActiveCitations(lastWithCitations?.citations ?? []);
    } catch (err) {
      setError(err instanceof Error ? err.message : t.chat.loadHistoryError);
    }
  };

  const handleNewChat = () => {
    setActiveSessionId(null);
    setMessages([]);
    setActiveCitations([]);
    setStatusMessage(null);
    setError(null);
  };

  const handleDeleteSession = async (e: React.MouseEvent, sessionId: string) => {
    e.stopPropagation();
    try {
      await deleteChatSessionApi(sessionId);
      setSessions((prev) => prev.filter((s) => s.id !== sessionId));
      if (activeSessionId === sessionId) {
        handleNewChat();
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t.chat.deleteError);
    }
  };

  const sendMessage = async (textToSend?: string) => {
    const content = (textToSend ?? input).trim();
    if (!content || streaming) {
      return;
    }

    setInput("");
    setError(null);
    setStreaming(true);
    setStatusMessage(t.chat.thinking);

    const tempUserId = `temp-user-${Date.now()}`;
    const tempAssistantId = `temp-assistant-${Date.now()}`;

    const optimisticUser: ChatMessage = {
      id: tempUserId,
      session_id: activeSessionId ?? "",
      role: "user",
      content,
      citations: [],
      tool_actions: [],
      created_at: new Date().toISOString(),
    };
    const optimisticAssistant: ChatMessage = {
      id: tempAssistantId,
      session_id: activeSessionId ?? "",
      role: "assistant",
      content: "",
      citations: [],
      tool_actions: [],
      created_at: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, optimisticUser, optimisticAssistant]);

    let collectedCitations: Citation[] = [];
    const collectedActions: ToolAction[] = [];

    try {
      await streamChat(
        { message: content, sessionId: activeSessionId },
        {
          onStatus: (msg) => setStatusMessage(msg),
          onToolAction: (action) => {
            collectedActions.push(action);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, tool_actions: [...collectedActions] } : m,
              ),
            );
          },
          onCitation: (cits) => {
            collectedCitations = cits;
            setActiveCitations(cits);
            setMessages((prev) =>
              prev.map((m) => (m.id === tempAssistantId ? { ...m, citations: cits } : m)),
            );
          },
          onToken: (token) => {
            setStatusMessage(null);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + token } : m,
              ),
            );
          },
          onDone: ({ session_id, message_id }) => {
            setActiveSessionId(session_id);
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId
                  ? {
                      ...m,
                      id: message_id,
                      session_id,
                      citations: collectedCitations,
                      tool_actions: collectedActions,
                    }
                  : m,
              ),
            );
            loadSessions();
          },
        },
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : t.chat.sendError);
    } finally {
      setStreaming(false);
      setStatusMessage(null);
    }
  };

  return (
    <div className="flex h-full flex-col lg:flex-row">
      {/* Left Panel: Sessions */}
      <section className="flex w-full shrink-0 flex-col border-b border-slate-200 bg-white lg:w-64 lg:border-b-0 lg:border-r">
        <div className="p-3">
          <button
            type="button"
            onClick={handleNewChat}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white transition hover:bg-indigo-700"
          >
            <MessageSquarePlus className="h-4 w-4" />
            <span>{t.chat.newChat}</span>
          </button>
        </div>

        <div className="max-h-40 flex-1 space-y-1 overflow-y-auto px-2 pb-3 lg:max-h-none">
          {sessions.length === 0 ? (
            <p className="px-2 py-4 text-center text-xs text-slate-400">{t.chat.noSessions}</p>
          ) : (
            sessions.map((session) => {
              const active = session.id === activeSessionId;
              return (
                <div
                  key={session.id}
                  onClick={() => handleSelectSession(session.id)}
                  className={`group flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-xs transition ${
                    active
                      ? "bg-indigo-50 font-semibold text-indigo-800"
                      : "text-slate-700 hover:bg-slate-100"
                  }`}
                >
                  <span className="truncate">{session.title}</span>
                  <button
                    type="button"
                    onClick={(e) => handleDeleteSession(e, session.id)}
                    className="ml-1 hidden rounded p-1 text-slate-400 hover:bg-red-50 hover:text-red-600 group-hover:block"
                    aria-label={t.chat.deleteSession}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </section>

      {/* Center Panel: Streaming Chat */}
      <section className="flex min-w-0 flex-1 flex-col bg-slate-50">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-5 py-3">
          <div>
            <h1 className="text-sm font-bold text-slate-900">{t.chat.headerTitle}</h1>
            <p className="text-[11px] text-slate-500">
              {t.chat.accessScope}: <span className="font-semibold">ALL</span>
              {user.role === "ADMIN" ? ` + ${t.chat.allDepartmentsAdmin}` : ` + ${user.department}`}
            </p>
          </div>
          <button
            type="button"
            onClick={() => setMobileCitationsOpen(true)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 xl:hidden"
          >
            <BookOpen className="h-3.5 w-3.5 text-indigo-600" />
            <span>
              {t.chat.citationsBtn} ({activeCitations.length})
            </span>
          </button>
        </header>

        <div className="flex-1 overflow-y-auto px-4 py-6 sm:px-6">
          {messages.length === 0 ? (
            <div className="mx-auto max-w-2xl py-8">
              <div className="mb-6 text-center">
                <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-100 text-indigo-600">
                  <Sparkles className="h-6 w-6" />
                </div>
                <h2 className="text-lg font-bold text-slate-900">{t.chat.emptyTitle}</h2>
                <p className="mt-1 text-xs text-slate-500">{t.chat.emptySubtitle}</p>
              </div>

              <div className="grid grid-cols-1 gap-3">
                {t.chat.quickPrompts.map((item) => (
                  <button
                    key={item.label}
                    type="button"
                    onClick={() => sendMessage(item.prompt)}
                    className="rounded-xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-indigo-300 hover:bg-indigo-50/40"
                  >
                    <span className="inline-block rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                      {item.label}
                    </span>
                    <p className="mt-1.5 text-sm text-slate-800">{item.prompt}</p>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="mx-auto max-w-3xl space-y-5">
              {messages.map((msg) => {
                const isUser = msg.role === "user";
                return (
                  <div
                    key={msg.id}
                    className={`flex gap-3 ${isUser ? "justify-end" : "justify-start"}`}
                  >
                    {!isUser && (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white">
                        <Bot className="h-4 w-4" />
                      </div>
                    )}

                    <div
                      className={`max-w-[85%] rounded-2xl px-4 py-3 shadow-sm ${
                        isUser
                          ? "bg-indigo-600 text-white"
                          : "border border-slate-200 bg-white text-slate-800"
                      }`}
                    >
                      {!isUser && msg.tool_actions.length > 0 && (
                        <div className="mb-2.5 flex flex-wrap gap-2">
                          {msg.tool_actions.map((act, idx) => (
                            <ToolBadge key={`${act.tool}-${idx}`} action={act} />
                          ))}
                        </div>
                      )}

                      {isUser ? (
                        <p className="whitespace-pre-wrap text-sm leading-relaxed">{msg.content}</p>
                      ) : msg.content ? (
                        <MarkdownText content={msg.content} />
                      ) : (
                        <span className="text-xs text-slate-400">...</span>
                      )}

                      {!isUser && msg.citations.length > 0 && (
                        <div className="mt-3 border-t border-slate-100 pt-2">
                          <button
                            type="button"
                            onClick={() => {
                              setActiveCitations(msg.citations);
                              setMobileCitationsOpen(true);
                            }}
                            className="inline-flex items-center gap-1 text-[11px] font-semibold text-indigo-600 hover:underline"
                          >
                            <BookOpen className="h-3 w-3" />
                            <span>{t.chat.viewCitations(msg.citations.length)}</span>
                          </button>
                        </div>
                      )}
                    </div>

                    {isUser && (
                      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-slate-200 text-slate-700">
                        <UserIcon className="h-4 w-4" />
                      </div>
                    )}
                  </div>
                );
              })}

              {statusMessage && (
                <div className="flex items-center gap-2 pl-11 text-xs font-medium text-indigo-600">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  <span>{statusMessage}</span>
                </div>
              )}
              <div ref={bottomRef} />
            </div>
          )}
        </div>

        {error && (
          <div className="mx-6 mb-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
            {error}
          </div>
        )}

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="border-t border-slate-200 bg-white p-4"
        >
          <div className="mx-auto flex max-w-3xl items-end gap-2">
            <textarea
              rows={2}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                  e.preventDefault();
                  sendMessage();
                }
              }}
              placeholder={t.chat.placeholder}
              className="flex-1 resize-none rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm outline-none transition focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20"
            />
            <button
              type="submit"
              disabled={streaming || !input.trim()}
              className="flex h-11 items-center gap-1.5 rounded-xl bg-indigo-600 px-4 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
            >
              {streaming ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Send className="h-4 w-4" />
              )}
              <span className="hidden sm:inline">{t.chat.send}</span>
            </button>
          </div>
        </form>
      </section>

      {/* Right Panel: Citations (Desktop) */}
      <aside className="hidden w-80 shrink-0 xl:block">
        <CitationPanel citations={activeCitations} />
      </aside>

      {/* Right Drawer: Citations (Mobile / Tablet) */}
      {mobileCitationsOpen && (
        <div className="fixed inset-0 z-50 flex justify-end xl:hidden">
          <div
            className="flex-1 bg-slate-950/40"
            onClick={() => setMobileCitationsOpen(false)}
            aria-hidden="true"
          />
          <div className="w-80 max-w-[90vw]">
            <CitationPanel
              citations={activeCitations}
              onCloseMobile={() => setMobileCitationsOpen(false)}
            />
          </div>
        </div>
      )}
    </div>
  );
}

export default function ChatPage() {
  return <AppShell>{(user) => <ChatWorkspace user={user} />}</AppShell>;
}
