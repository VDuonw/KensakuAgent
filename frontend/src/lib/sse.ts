import { API_BASE } from "@/lib/api";
import { getToken, redirectToLogin } from "@/lib/auth";
import type { Citation, ToolAction } from "@/types";

export interface StreamHandlers {
  onStatus?: (message: string) => void;
  onToolAction?: (action: ToolAction) => void;
  onCitation?: (citations: Citation[]) => void;
  onToken?: (token: string) => void;
  onDone?: (payload: { session_id: string; message_id: string }) => void;
}

function dispatchFrame(rawBlock: string, handlers: StreamHandlers): void {
  const lines = rawBlock.split("\n");
  let eventName = "";
  const dataLines: string[] = [];

  for (const line of lines) {
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trim());
    }
  }

  if (!eventName || dataLines.length === 0) {
    return;
  }

  const parsed = JSON.parse(dataLines.join("\n")) as unknown;
  switch (eventName) {
    case "status": {
      const payload = parsed as { message: string };
      handlers.onStatus?.(payload.message);
      break;
    }
    case "tool_action": {
      handlers.onToolAction?.(parsed as ToolAction);
      break;
    }
    case "citation": {
      handlers.onCitation?.(parsed as Citation[]);
      break;
    }
    case "token": {
      const payload = parsed as { token: string };
      handlers.onToken?.(payload.token);
      break;
    }
    case "done": {
      handlers.onDone?.(parsed as { session_id: string; message_id: string });
      break;
    }
    default:
      break;
  }
}

export async function streamChat(
  params: { message: string; sessionId?: string | null },
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const token = getToken();
  const response = await fetch(`${API_BASE}/api/v1/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({
      message: params.message,
      session_id: params.sessionId || null,
    }),
    signal,
  });

  if (response.status === 401) {
    redirectToLogin();
    throw new Error("Unauthorized");
  }

  if (!response.ok || !response.body) {
    throw new Error(`Chat stream failed (${response.status})`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) {
      break;
    }

    buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const block = buffer.slice(0, boundary).trim();
      buffer = buffer.slice(boundary + 2);
      if (block) {
        dispatchFrame(block, handlers);
      }
      boundary = buffer.indexOf("\n\n");
    }
  }

  const trailing = buffer.trim();
  if (trailing) {
    dispatchFrame(trailing, handlers);
  }
}
