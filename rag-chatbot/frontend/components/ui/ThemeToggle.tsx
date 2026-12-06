"use client";
import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { IconButton } from "./IconButton";

export function ThemeToggle({ align }: { align?: "center" | "start" | "end" }) {
  const { resolvedTheme, setTheme } = useTheme();
  return (
    <IconButton label="Toggle theme" align={align} onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}>
      {/* Both icons render; CSS picks one, so there is no hydration mismatch or flash. */}
      <Sun className="hidden size-5 dark:block" aria-hidden />
      <Moon className="size-5 dark:hidden" aria-hidden />
    </IconButton>
  );
}
