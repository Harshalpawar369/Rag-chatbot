import { ThemeToggle } from "@/components/ui/ThemeToggle";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <main className="relative flex min-h-dvh items-center justify-center p-6">
      <div className="absolute right-4 top-4"><ThemeToggle align="end" /></div>
      {children}
    </main>
  );
}
