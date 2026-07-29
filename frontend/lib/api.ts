/**
 * Backend client.
 *
 * The SSE stream is read with `fetch` + a ReadableStream reader rather than
 * `EventSource`, because EventSource cannot issue a POST and the question has
 * to go in a request body.
 */

import type { BackendConfig, ServerEvent } from "./types-legacy";

export const API_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";

export async function fetchConfig(): Promise<BackendConfig | null> {
  try {
    const response = await fetch(`${API_URL}/api/config`, { cache: "no-store" });
    if (!response.ok) return null;
    return (await response.json()) as BackendConfig;
  } catch {
    return null;
  }
}

/**
 * POST a question and yield each server event as it arrives.
 *
 * SSE frames are `data: {...}\n\n`. A chunk from the network can split a frame
 * anywhere, so a buffer is carried across reads and only complete frames
 * (terminated by a blank line) are parsed.
 */
export async function* streamAsk(
  question: string,
  sessionId: string,
  signal?: AbortSignal,
): AsyncGenerator<ServerEvent> {
  const response = await fetch(`${API_URL}/api/ask/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, session_id: sessionId, use_memory: true }),
    signal,
  });

  if (!response.ok || !response.body) {
    const detail = await response.text().catch(() => "");
    throw new Error(
      `Backend returned ${response.status}. ${detail.slice(0, 300)}`.trim(),
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });

      // Frames are separated by a blank line; keep the trailing partial.
      const frames = buffer.split("\n\n");
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        for (const line of frame.split("\n")) {
          if (!line.startsWith("data: ")) continue;
          const payload = line.slice(6).trim();
          if (!payload) continue;
          try {
            yield JSON.parse(payload) as ServerEvent;
          } catch {
            // A malformed frame should not kill an otherwise healthy stream.
          }
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}

export async function clearSession(sessionId: string): Promise<void> {
  await fetch(`${API_URL}/api/session/clear`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId }),
  }).catch(() => undefined);
}
