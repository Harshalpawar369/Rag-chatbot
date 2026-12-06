"use client";
import { LogOut } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { IconButton } from "@/components/ui/IconButton";
import { ThemeToggle } from "@/components/ui/ThemeToggle";
import type { Conversation } from "@/lib/types";

export function Sidebar({
  conversations, activeId, email, onNew, onSelect, onOpenDocuments, onLogout,
}: {
  conversations: Conversation[]; activeId: string | null; email: string;
  onNew: () => void; onSelect: (id: string) => void; onOpenDocuments: () => void; onLogout: () => void;
}) {
  return (
    <nav aria-label="Chat history" className="flex h-full w-72 max-w-[85vw] flex-col border-r border-zinc-200 bg-zinc-50 dark:border-zinc-800 dark:bg-zinc-900">
      <div className="p-3">
        <p className="mb-3 px-1 text-lg font-semibold">Answerbase</p>
        <Button className="w-full" onClick={onNew}>New chat</Button>
      </div>

      <ul className="flex-1 space-y-0.5 overflow-y-auto px-2">
        {conversations.length === 0 && (
          <li className="px-2 py-3 text-sm text-zinc-600 dark:text-zinc-400">Your chats will appear here.</li>
        )}
        {conversations.map((c) => (
          <li key={c.id}>
            <button
              type="button"
              onClick={() => onSelect(c.id)}
              aria-current={c.id === activeId ? "page" : undefined}
              className={`h-11 w-full truncate rounded-lg px-3 text-left text-sm transition-colors focus-visible:outline-2 focus-visible:outline-blue-500 ${
                c.id === activeId ? "bg-zinc-200 dark:bg-zinc-800" : "hover:bg-zinc-200/60 dark:hover:bg-zinc-800/60"
              }`}
            >
              {c.title}
            </button>
          </li>
        ))}
      </ul>

      <div className="border-t border-zinc-200 p-3 dark:border-zinc-800">
        <p className="mb-2 truncate px-1 text-xs text-zinc-600 dark:text-zinc-400">{email}</p>
        <div className="flex items-center justify-between">
          <Button variant="secondary" onClick={onOpenDocuments}>Your files</Button>
          <div className="flex">
            <ThemeToggle align="end" />
            <IconButton label="Log out" align="end" onClick={onLogout}><LogOut className="size-5" aria-hidden /></IconButton>
          </div>
        </div>
      </div>
    </nav>
  );
}
