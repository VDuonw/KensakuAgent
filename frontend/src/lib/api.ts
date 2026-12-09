import { getToken, redirectToLogin } from "@/lib/auth";
import type {
  ChatMessage,
  ChatSession,
  Department,
  DepartmentScope,
  DocumentItem,
  NippouReport,
  TicketItem,
  TicketPriority,
  TicketStatus,
  TokenResponse,
  User,
} from "@/types";

export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getToken();
  const headers = new Headers(init.headers);

  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!(init.body instanceof FormData) && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers,
  });

  if (response.status === 401) {
    redirectToLogin();
    throw new Error("Unauthorized");
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const payload = (await response.json()) as { detail?: string };
      if (payload.detail) {
        message = payload.detail;
      }
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(message);
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}

export async function loginApi(email: string, password: string): Promise<TokenResponse> {
  return apiFetch<TokenResponse>("/api/v1/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export async function getMeApi(): Promise<User> {
  return apiFetch<User>("/api/v1/auth/me");
}

export async function listDocumentsApi(): Promise<DocumentItem[]> {
  return apiFetch<DocumentItem[]>("/api/v1/documents");
}

export async function uploadDocumentApi(params: {
  file: File;
  departmentScope: DepartmentScope;
  title?: string;
}): Promise<DocumentItem> {
  const formData = new FormData();
  formData.append("file", params.file);
  formData.append("department_scope", params.departmentScope);
  if (params.title && params.title.trim()) {
    formData.append("title", params.title.trim());
  }
  return apiFetch<DocumentItem>("/api/v1/documents/upload", {
    method: "POST",
    body: formData,
  });
}

export async function deleteDocumentApi(documentId: string): Promise<void> {
  return apiFetch<void>(`/api/v1/documents/${documentId}`, {
    method: "DELETE",
  });
}

export async function listChatSessionsApi(): Promise<ChatSession[]> {
  return apiFetch<ChatSession[]>("/api/v1/chat/sessions");
}

export async function listSessionMessagesApi(sessionId: string): Promise<ChatMessage[]> {
  return apiFetch<ChatMessage[]>(`/api/v1/chat/sessions/${sessionId}/messages`);
}

export async function deleteChatSessionApi(sessionId: string): Promise<void> {
  return apiFetch<void>(`/api/v1/chat/sessions/${sessionId}`, {
    method: "DELETE",
  });
}

export async function listNippouApi(reportDate?: string): Promise<NippouReport[]> {
  const query = reportDate ? `?report_date=${encodeURIComponent(reportDate)}` : "";
  return apiFetch<NippouReport[]>(`/api/v1/nippou${query}`);
}

export async function createNippouApi(payload: {
  done_tasks: string;
  issues: string;
  next_plan: string;
  report_date?: string;
}): Promise<NippouReport> {
  return apiFetch<NippouReport>("/api/v1/nippou", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function listTicketsApi(statusFilter?: TicketStatus | "ALL"): Promise<TicketItem[]> {
  const query =
    statusFilter && statusFilter !== "ALL"
      ? `?status=${encodeURIComponent(statusFilter)}`
      : "";
  return apiFetch<TicketItem[]>(`/api/v1/tickets${query}`);
}

export async function createTicketApi(payload: {
  title: string;
  description: string;
  priority: TicketPriority;
  target_department: Department;
}): Promise<TicketItem> {
  return apiFetch<TicketItem>("/api/v1/tickets", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function updateTicketStatusApi(
  ticketId: string,
  status: TicketStatus,
): Promise<TicketItem> {
  return apiFetch<TicketItem>(`/api/v1/tickets/${ticketId}`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}
