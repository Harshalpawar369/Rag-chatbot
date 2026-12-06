"use client";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";

export function GoogleCallback() {
  const router = useRouter();
  const params = useSearchParams();
  const [failed, setFailed] = useState(false);
  const ran = useRef(false);

  useEffect(() => {
    if (ran.current) return; // the one-time code must be used once
    ran.current = true;
    const code = params.get("code"), state = params.get("state");
    if (!code || !state) return setFailed(true);
    api(`/auth/google/callback?code=${encodeURIComponent(code)}&state=${encodeURIComponent(state)}`)
      .then(() => router.replace("/dashboard"))
      .catch(() => setFailed(true));
  }, [params, router]);

  return failed ? (
    <p role="alert">Google sign-in failed. <Link href="/login" className="text-blue-600 underline dark:text-blue-400">Back to log in</Link></p>
  ) : (
    <p role="status">Signing you in…</p>
  );
}
