export type UserRole = "ADMIN" | "MANAGER" | "STAFF";
export type Department = "IT" | "HR" | "SALES" | "GENERAL";
export type DepartmentScope = "ALL" | "IT" | "HR" | "SALES";
export type DocumentStatus = "PENDING" | "INDEXED" | "FAILED";
export type TicketPriority = "LOW" | "MEDIUM" | "HIGH";
export type TicketStatus = "OPEN" | "IN_PROGRESS" | "RESOLVED";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  department: Department;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface DocumentItem {
  id: string;
  title: string;
  filename: string;
  file_type: string;
  department_scope: DepartmentScope;
  status: DocumentStatus;
  chunk_count: number;
  error_message: string | null;
  uploaded_by: string | null;
  created_at: string;
}

export interface Citation {
  document_id: string;
  document_title: string;
  page_number: number;
  snippet: string;
  score: number;
}

export interface ToolAction {
  tool: string;
  arguments: Record<string, unknown>;
  record_id: string | null;
  result: Record<string, unknown>;
}

export interface ChatSession {
  id: string;
  user_id: string;
  title: string;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[];
  tool_actions: ToolAction[];
  created_at: string;
}

export interface NippouReport {
  id: string;
  user_id: string;
  report_date: string;
  done_tasks: string;
  issues: string;
  next_plan: string;
  created_at: string;
}

export interface TicketItem {
  id: string;
  created_by: string;
  title: string;
  description: string;
  priority: TicketPriority;
  target_department: Department;
  status: TicketStatus;
  created_at: string;
}
