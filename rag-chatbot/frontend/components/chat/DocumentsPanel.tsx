"use client";
import { X } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { IconButton } from "@/components/ui/IconButton";
import { ACCEPT, MAX_MB, useUploader } from "@/hooks/useUploader";
import { api } from "@/lib/api";
import type { Doc } from "@/lib/types";
import { UploadStatus } from "./UploadStatus";

/** Manage uploaded files (list + delete). Uploading is done from the paperclip in the chat bar, but works here too. */
export default function DocumentsPanel({ onClose }: { onClose: () => void }) {
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const load = useCallback(() => api<Doc[]>("/documents").then(setDocs).catch((e) => setError(e.message)), []);
  const { items, upload, dismiss, uploading } = useUploader(load);
  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function remove(id: string) {
    try { await api(`/documents/${id}`, { method: "DELETE" }); await load(); }
    catch (e) { setError((e as Error).message); }
  }

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-black/50" onClick={onClose}>
      <aside
        role="dialog" aria-modal="true" aria-labelledby="docs-title" onClick={(e) => e.stopPropagation()}
        className="flex h-full w-full max-w-md flex-col border-l border-zinc-200 bg-white p-4 dark:border-zinc-800 dark:bg-zinc-950"
      >
        <div className="flex items-center justify-between">
          <h2 id="docs-title" className="text-lg font-semibold">Your files</h2>
          <IconButton label="Close" align="end" onClick={onClose}><X className="size-5" aria-hidden /></IconButton>
        </div>

        <input
          ref={fileRef} type="file" multiple accept={ACCEPT} className="sr-only" tabIndex={-1} aria-hidden="true"
          onChange={(e) => { if (e.target.files?.length) upload(e.target.files); e.target.value = ""; }}
        />
        <Button className="mt-4" disabled={uploading} onClick={() => fileRef.current?.click()}>
          {uploading ? "Indexing…" : "Add files"}
        </Button>
        <p className="mt-2 text-xs text-zinc-600 dark:text-zinc-400">
          PDF, DOCX, TXT, MD or CSV, up to {MAX_MB} MB each. Only you can search your files.
        </p>
        <div className="mt-3"><UploadStatus items={items} onDismiss={dismiss} /></div>
        {error && <p role="alert" className="mt-1 text-sm text-red-600 dark:text-red-400">{error}</p>}

        <ul className="mt-2 flex-1 divide-y divide-zinc-200 overflow-y-auto border-y border-zinc-200 dark:divide-zinc-800 dark:border-zinc-800">
          {docs?.length === 0 && <li className="py-4 text-sm text-zinc-600 dark:text-zinc-400">No files yet.</li>}
          {docs?.map((d) => (
            <li key={d.id} className="flex items-center justify-between gap-3 py-2">
              <div className="min-w-0">
                <p className="truncate text-sm">{d.filename}</p>
                <p className="text-xs text-zinc-600 dark:text-zinc-400">{d.chunks} passages indexed</p>
              </div>
              <Button variant="ghost" aria-label={`Delete ${d.filename}`} onClick={() => remove(d.id)}>Delete</Button>
            </li>
          ))}
        </ul>
      </aside>
    </div>
  );
}
