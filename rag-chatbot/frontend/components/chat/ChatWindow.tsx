"use client";
import { useEffect, useRef } from "react";
import { Button } from "@/components/ui/Button";
import type { ChatError } from "@/hooks/useChat";
import type { Message } from "@/lib/types";
import { ChatInput } from "./ChatInput";
import { MessageBubble } from "./MessageBubble";

export function ChatWindow({
  messages, running, error, onSend, onRetry, onDismissError,
}: {
  messages: Message[]; running: boolean; error: ChatError | null;
  onSend: (t: string) => void; onRetry: () => void; onDismissError: () => void;
}) {
  const endRef = useRef<HTMLDivElement>(null);
  useEffect(() => { endRef.current?.scrollIntoView({ block: "end" }); }, [messages, error]);

  return (
    <section className="flex min-h-0 flex-1 flex-col" aria-label="Conversation">
      <div className="flex-1 overflow-y-auto">
        {messages.length === 0 && !error ? (
          <div className="mx-auto flex h-full max-w-md flex-col items-center justify-center gap-2 p-6 text-center">
            <h2 className="text-xl font-semibold">Ask questions about your files</h2>
            <p className="text-sm text-zinc-600 dark:text-zinc-400">
              Use the paperclip below to attach a document, then ask anything about it. Answers come from your files.
            </p>
          </div>
        ) : (
          <div className="mx-auto flex max-w-3xl flex-col gap-6 p-3 sm:p-4" aria-live="polite">
            {messages.map((m) => <MessageBubble key={m.id} message={m} />)}
            {running && messages[messages.length - 1]?.role === "user" && (
              <p className="text-sm text-zinc-600 dark:text-zinc-400" role="status">Thinking…</p>
            )}
            {error && (
              <div role="alert" className="rounded-lg border border-red-600/40 p-3 text-sm">
                <p className="text-red-700 dark:text-red-400">{error.message}</p>
                <div className="mt-2 flex gap-2">
                  {error.code !== "invalid" && <Button className="h-9" onClick={onRetry}>Try again</Button>}
                  <Button variant="ghost" className="h-9" onClick={onDismissError}>Dismiss</Button>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        )}
      </div>
      <ChatInput onSend={onSend} disabled={running} />
    </section>
  );
}
