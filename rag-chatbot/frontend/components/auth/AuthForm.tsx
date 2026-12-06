"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/Button";
import { api } from "@/lib/api";

const inputCls =
  "h-11 w-full rounded-lg border border-zinc-300 bg-white px-3 text-sm focus-visible:outline-2 focus-visible:outline-blue-500 dark:border-zinc-700 dark:bg-zinc-900";

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const justRegistered = useSearchParams().get("registered") === "1";
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const isLogin = mode === "login";

  async function submit(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const email = String(f.get("email")), password = String(f.get("password"));
    setBusy(true);
    setError(null);
    try {
      if (isLogin) {
        await api("/auth/login", { method: "POST", body: new URLSearchParams({ username: email, password }) });
        router.push("/dashboard");
      } else {
        await api("/auth/register", { method: "POST", body: JSON.stringify({ email, password }) });
        router.push("/login?registered=1");
      }
    } catch (err) {
      setError((err as Error).message);
      setBusy(false);
    }
  }

  async function google() {
    try {
      const { authorization_url } = await api<{ authorization_url: string }>("/auth/google/authorize");
      window.location.href = authorization_url;
    } catch {
      setError("Google sign-in is not available right now.");
    }
  }

  return (
    <div className="w-full max-w-sm">
      <h1 className="text-2xl font-semibold">{isLogin ? "Log in to Answerbase" : "Create your account"}</h1>
      <p className="mt-1 text-sm text-zinc-600 dark:text-zinc-400">
        {isLogin ? "Welcome back." : "Upload PDFs and ask questions about them."}
      </p>

      {justRegistered && isLogin && (
        <p role="status" className="mt-4 rounded-lg border border-blue-600/40 p-3 text-sm">
          Account created. Log in to continue.
        </p>
      )}

      <form onSubmit={submit} className="mt-6 space-y-4" noValidate={false}>
        <div>
          <label htmlFor="email" className="mb-1 block text-sm font-medium">Email</label>
          <input id="email" name="email" type="email" required autoComplete="email" className={inputCls} />
        </div>
        <div>
          <label htmlFor="password" className="mb-1 block text-sm font-medium">Password</label>
          <input
            id="password" name="password" type="password" required minLength={8} maxLength={128}
            autoComplete={isLogin ? "current-password" : "new-password"} className={inputCls}
          />
          {!isLogin && <p className="mt-1 text-xs text-zinc-600 dark:text-zinc-400">At least 8 characters.</p>}
        </div>
        {error && <p role="alert" className="text-sm text-red-600 dark:text-red-400">{error}</p>}
        <Button type="submit" className="w-full" disabled={busy}>
          {busy ? "Please wait" : isLogin ? "Log in" : "Create account"}
        </Button>
      </form>

      <div className="my-5 border-t border-zinc-200 dark:border-zinc-800" />
      <Button variant="secondary" className="w-full" onClick={google}>Continue with Google</Button>

      <p className="mt-6 text-sm text-zinc-600 dark:text-zinc-400">
        {isLogin ? "New here? " : "Already have an account? "}
        <Link href={isLogin ? "/register" : "/login"} className="font-medium text-blue-600 underline-offset-2 hover:underline dark:text-blue-400">
          {isLogin ? "Create an account" : "Log in"}
        </Link>
      </p>
    </div>
  );
}
