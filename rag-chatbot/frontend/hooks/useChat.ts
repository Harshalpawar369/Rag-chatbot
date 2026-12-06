"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { WS_URL } from "@/lib/config";
import type { Message } from "@/lib/types";

/** AG-UI event stream over WebSocket. RUN_ERROR.code: invalid | rate_limited | busy | timeout | llm_error | error */
type AgUiEvent =
  | { type: "RUN_STARTED"; threadId: string; runId: string }
  | { type: "TEXT_MESSAGE_START"; messageId: string; role: "assistant" }
  | { type: "TEXT_MESSAGE_CONTENT"; messageId: string; delta: string }
  | { type: "TEXT_MESSAGE_END"; messageId: string }
  | { type: "RUN_FINISHED"; threadId: string; runId: string }
  | { type: "RUN_ERROR"; message: string; code?: string }
  | { type: "CUSTOM"; name: string; value: { id: string; title: string } };

export interface ChatError { code: string; message: string }

// Server gives up after 60s; this only fires if the connection silently dies.
const WATCHDOG_MS = 70_000;

export function useChat(onConversation: () => void) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<ChatError | null>(null);
  const [conversationId, setConversationId] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const convRef = useRef<string | null>(null);
  const runningRef = useRef(false);
  const wasNewRef = useRef(false);
  const currentMsgRef = useRef<string | null>(null);
  const lastTextRef = useRef("");
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const cbRef = useRef(onConversation);
  cbRef.current = onConversation;

  const clearWatchdog = useCallback(() => {
    if (timerRef.current) clearTimeout(timerRef.current);
    timerRef.current = null;
  }, []);

  const finish = useCallback(() => {
    clearWatchdog();
    runningRef.current = false;
    currentMsgRef.current = null;
    setRunning(false);
  }, [clearWatchdog]);

  const fail = useCallback((code: string, message: string) => {
    const partial = currentMsgRef.current;
    if (partial) setMessages((m) => m.filter((x) => x.id !== partial)); // drop the unfinished answer
    if (wasNewRef.current) { // server discarded the empty chat, so start fresh on retry
      convRef.current = null;
      setConversationId(null);
      cbRef.current();
    }
    finish();
    setError({ code, message });
  }, [finish]);

  const armWatchdog = useCallback(() => {
    clearWatchdog();
    timerRef.current = setTimeout(() => {
      if (!runningRef.current) return;
      const ws = wsRef.current;
      wsRef.current = null;
      ws?.close();
      fail("timeout", "This is taking longer than expected. Please try again.");
    }, WATCHDOG_MS);
  }, [clearWatchdog, fail]);

  const handle = useCallback((ev: AgUiEvent) => {
    if (runningRef.current && ev.type !== "RUN_FINISHED" && ev.type !== "RUN_ERROR") armWatchdog();
    switch (ev.type) {
      case "CUSTOM":
        if (ev.name === "conversation") {
          const isNew = convRef.current !== ev.value.id;
          convRef.current = ev.value.id;
          setConversationId(ev.value.id);
          if (isNew) cbRef.current();
        }
        break;
      case "TEXT_MESSAGE_START":
        currentMsgRef.current = ev.messageId;
        setMessages((m) => [...m, { id: ev.messageId, role: "assistant", content: "" }]);
        break;
      case "TEXT_MESSAGE_CONTENT":
        setMessages((m) => m.map((x) => (x.id === ev.messageId ? { ...x, content: x.content + ev.delta } : x)));
        break;
      case "RUN_FINISHED":
        finish();
        break;
      case "RUN_ERROR":
        fail(ev.code ?? "error", ev.message);
        break;
    }
  }, [armWatchdog, fail, finish]);

  const socket = useCallback(
    () =>
      new Promise<WebSocket>((resolve, reject) => {
        const cur = wsRef.current;
        if (cur && cur.readyState === WebSocket.OPEN) return resolve(cur);
        const ws = new WebSocket(`${WS_URL}/ws/chat`);
        ws.onopen = () => { wsRef.current = ws; resolve(ws); };
        ws.onerror = () => reject(new Error("Could not connect. Check that you are logged in and the server is running."));
        ws.onmessage = (e) => handle(JSON.parse(e.data) as AgUiEvent);
        ws.onclose = () => {
          if (wsRef.current === ws) wsRef.current = null;
          if (runningRef.current) fail("error", "Connection lost. Please try again.");
        };
      }),
    [handle, fail],
  );

  useEffect(() => () => { clearWatchdog(); wsRef.current?.close(); }, [clearWatchdog]);

  const send = useCallback(async (text: string, isRetry = false) => {
    setError(null);
    lastTextRef.current = text;
    wasNewRef.current = convRef.current === null;
    if (!isRetry) setMessages((m) => [...m, { id: crypto.randomUUID(), role: "user", content: text }]);
    runningRef.current = true;
    setRunning(true);
    armWatchdog();
    try {
      const ws = await socket();
      ws.send(JSON.stringify({ conversation_id: convRef.current, message: text }));
    } catch (e) {
      fail("error", (e as Error).message);
    }
  }, [armWatchdog, fail, socket]);

  const retry = useCallback(() => { if (lastTextRef.current) send(lastTextRef.current, true); }, [send]);
  const dismissError = useCallback(() => setError(null), []);

  const open = useCallback(async (id: string | null) => {
    convRef.current = id;
    setConversationId(id);
    setError(null);
    setMessages(id ? await api<Message[]>(`/conversations/${id}/messages`) : []);
  }, []);

  return { messages, running, error, conversationId, send, retry, dismissError, open };
}
