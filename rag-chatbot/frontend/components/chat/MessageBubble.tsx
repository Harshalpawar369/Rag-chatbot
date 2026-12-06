import type { Message } from "@/lib/types";

export function MessageBubble({ message }: { message: Message }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl bg-zinc-100 px-4 py-2.5 text-sm leading-relaxed dark:bg-zinc-800">
          {message.content}
        </p>
      </div>
    );
  }
  return <p className="whitespace-pre-wrap break-words text-sm leading-relaxed">{message.content || "…"}</p>;
}
