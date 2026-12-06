"use client";
import { Menu } from "lucide-react";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { IconButton } from "@/components/ui/IconButton";
import { useChat } from "@/hooks/useChat";
import { api, ApiError } from "@/lib/api";
import type { Conversation, User } from "@/lib/types";
import { ChatWindow } from "./ChatWindow";
import { Sidebar } from "./Sidebar";

// Loaded only when the panel is first opened: keeps the initial bundle small.
const DocumentsPanel = dynamic(() => import("./DocumentsPanel"));

export function Dashboard() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [navOpen, setNavOpen] = useState(false);
  const [docsOpen, setDocsOpen] = useState(false);

  const refresh = useCallback(
    () => api<Conversation[]>("/conversations").then(setConversations).catch(() => {}),
    [],
  );
  const chat = useChat(refresh);

  useEffect(() => {
    api<User>("/users/me").then(setUser).catch((e) => e instanceof ApiError && e.status === 401 && router.replace("/login"));
    refresh();
  }, [refresh, router]);

  async function logout() {
    await api("/auth/logout", { method: "POST" }).catch(() => {});
    router.replace("/login");
  }

  if (!user) return <p role="status" className="p-6 text-sm">Loading…</p>;

  return (
    <div className="flex h-dvh">
      <div className={`fixed inset-y-0 left-0 z-30 transition-transform md:static md:translate-x-0 ${navOpen ? "translate-x-0" : "-translate-x-full"}`}>
        <Sidebar
          conversations={conversations} activeId={chat.conversationId} email={user.email}
          onNew={() => { chat.open(null); setNavOpen(false); }}
          onSelect={(id) => { chat.open(id); setNavOpen(false); }}
          onOpenDocuments={() => setDocsOpen(true)} onLogout={logout}
        />
      </div>
      {navOpen && <button aria-label="Close menu" className="fixed inset-0 z-20 bg-black/50 md:hidden" onClick={() => setNavOpen(false)} />}

      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 items-center gap-1 px-2 md:hidden">
          <IconButton label="Open menu" align="start" onClick={() => setNavOpen(true)}><Menu className="size-5" aria-hidden /></IconButton>
          <span className="font-semibold">Answerbase</span>
        </header>
        <ChatWindow
          messages={chat.messages} running={chat.running} error={chat.error}
          onSend={(text) => chat.send(text)} onRetry={chat.retry} onDismissError={chat.dismissError}
        />
      </main>

      {docsOpen && <DocumentsPanel onClose={() => setDocsOpen(false)} />}
    </div>
  );
}
