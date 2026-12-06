"use client";
import type { ReactNode } from "react";

/** Square 44px icon button. Tooltip shows on hover AND keyboard focus; aria-label carries the name. */
export function IconButton({
  label, shortcut, onClick, children, align = "center", side = "bottom", disabled,
}: {
  label: string; shortcut?: string; onClick?: () => void; children: ReactNode;
  align?: "center" | "start" | "end"; side?: "top" | "bottom"; disabled?: boolean;
}) {
  const x = align === "start" ? "left-0" : align === "end" ? "right-0" : "left-1/2 -translate-x-1/2";
  const y = side === "top" ? "bottom-full mb-1" : "top-full mt-1";
  return (
    <span className="group relative inline-flex">
      <button
        type="button" aria-label={label} onClick={onClick} disabled={disabled}
        className="inline-flex size-11 items-center justify-center rounded-lg text-zinc-600 transition-colors hover:bg-zinc-100 focus-visible:outline-2 focus-visible:outline-blue-500 disabled:opacity-50 dark:text-zinc-300 dark:hover:bg-zinc-800"
      >
        {children}
      </button>
      <span
        role="tooltip"
        className={`pointer-events-none absolute z-50 whitespace-nowrap rounded-md border border-zinc-200 bg-white px-2 py-1 text-xs text-zinc-900 opacity-0 shadow-sm transition-opacity group-hover:opacity-100 group-focus-within:opacity-100 dark:border-zinc-700 dark:bg-zinc-900 dark:text-white ${x} ${y}`}
      >
        {label}
        {shortcut && <kbd className="ml-2 text-zinc-500">{shortcut}</kbd>}
      </span>
    </span>
  );
}
