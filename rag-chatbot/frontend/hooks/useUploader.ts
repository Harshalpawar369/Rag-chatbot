"use client";
import { useCallback, useState } from "react";
import { api } from "@/lib/api";

export const ACCEPT = ".pdf,.docx,.txt,.md,.csv";
export const MAX_MB = 10;
const EXT = ACCEPT.split(",");

export interface UploadItem { id: string; name: string; status: "uploading" | "done" | "error"; message?: string }

export function useUploader(onDone?: () => void) {
  const [items, setItems] = useState<UploadItem[]>([]);
  const patch = (id: string, p: Partial<UploadItem>) => setItems((i) => i.map((x) => (x.id === id ? { ...x, ...p } : x)));
  const dismiss = useCallback((id: string) => setItems((i) => i.filter((x) => x.id !== id)), []);

  const upload = useCallback(async (files: FileList | File[]) => {
    for (const file of Array.from(files)) {
      const id = crypto.randomUUID();
      setItems((i) => [...i, { id, name: file.name, status: "uploading" }]);
      const ext = "." + (file.name.split(".").pop() ?? "").toLowerCase();
      if (!EXT.includes(ext)) { patch(id, { status: "error", message: "Unsupported type. Use PDF, DOCX, TXT, MD or CSV." }); continue; }
      if (file.size > MAX_MB * 1024 * 1024) { patch(id, { status: "error", message: `Larger than ${MAX_MB} MB.` }); continue; }
      try {
        const body = new FormData();
        body.append("file", file);
        await api("/documents", { method: "POST", body, signal: AbortSignal.timeout(180_000) });
        patch(id, { status: "done" });
        onDone?.();
        setTimeout(() => dismiss(id), 6000);
      } catch (e) {
        const timedOut = e instanceof DOMException && (e.name === "TimeoutError" || e.name === "AbortError");
        patch(id, { status: "error", message: timedOut ? "Taking too long. Try a smaller file." : (e as Error).message });
      }
    }
  }, [dismiss, onDone]);

  return { items, upload, dismiss, uploading: items.some((x) => x.status === "uploading") };
}
