"use client";
import { Paperclip } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/ui/Button";
import { IconButton } from "@/components/ui/IconButton";
import { ACCEPT, MAX_MB, useUploader } from "@/hooks/useUploader";
import { UploadStatus } from "./UploadStatus";

export function ChatInput({ onSend, disabled }: { onSend: (t: string) => void; disabled: boolean }) {
  const [value, setValue] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const areaRef = useRef<HTMLTextAreaElement>(null);
  const { items, upload, dismiss } = useUploader();

  useEffect(() => {
    const el = areaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 160)}px`;
  }, [value]);

  function submit() {
    const text = value.trim();
    if (!text || disabled) return;
    onSend(text);
    setValue("");
  }

  return (
    <form onSubmit={(e) => { e.preventDefault(); submit(); }} className="mx-auto w-full max-w-3xl p-3 sm:p-4">
      <UploadStatus items={items} onDismiss={dismiss} />
      <div className="rounded-xl border border-zinc-300 bg-white focus-within:outline-2 focus-within:outline-blue-500 dark:border-zinc-700 dark:bg-zinc-900">
        <label htmlFor="message" className="sr-only">Message</label>
        <textarea
          ref={areaRef} id="message" rows={1} value={value} maxLength={2000} placeholder="Ask about your files"
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); submit(); } }}
          className="block min-h-12 w-full resize-none bg-transparent px-3 pt-3 text-base outline-none sm:text-sm"
        />
        <div className="flex items-center justify-between p-1.5">
          <input
            ref={fileRef} type="file" multiple accept={ACCEPT} className="sr-only" tabIndex={-1} aria-hidden="true"
            onChange={(e) => { if (e.target.files?.length) upload(e.target.files); e.target.value = ""; }}
          />
          <IconButton label="Attach files" side="top" align="start" onClick={() => fileRef.current?.click()}>
            <Paperclip className="size-5" aria-hidden />
          </IconButton>
          <Button type="submit" disabled={disabled || !value.trim()}>Send</Button>
        </div>
      </div>
      <p className="mt-1.5 text-xs text-zinc-600 dark:text-zinc-400">
        Attach PDF, DOCX, TXT, MD or CSV files (up to {MAX_MB} MB each).
      </p>
    </form>
  );
}
