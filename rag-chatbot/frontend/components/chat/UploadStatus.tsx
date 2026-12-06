import { Button } from "@/components/ui/Button";
import type { UploadItem } from "@/hooks/useUploader";

export function UploadStatus({ items, onDismiss }: { items: UploadItem[]; onDismiss: (id: string) => void }) {
  if (items.length === 0) return null;
  return (
    <ul className="mb-2 space-y-1" aria-live="polite">
      {items.map((u) => (
        <li
          key={u.id}
          className="flex items-center justify-between gap-2 rounded-lg border border-zinc-200 px-3 py-1.5 text-sm dark:border-zinc-800"
        >
          <span className="min-w-0 truncate">{u.name}</span>
          <span className="flex shrink-0 items-center gap-2">
            <span className={u.status === "error" ? "text-red-600 dark:text-red-400" : "text-zinc-600 dark:text-zinc-400"}>
              {u.status === "uploading" ? "Indexing…" : u.status === "done" ? "Added" : u.message}
            </span>
            {u.status === "error" && (
              <Button variant="ghost" className="h-8 px-2" onClick={() => onDismiss(u.id)}>Dismiss</Button>
            )}
          </span>
        </li>
      ))}
    </ul>
  );
}
