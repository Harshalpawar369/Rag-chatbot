import { Suspense } from "react";
import { GoogleCallback } from "@/components/auth/GoogleCallback";

export default function CallbackPage() {
  return (
    <main className="flex min-h-dvh items-center justify-center p-6">
      <Suspense><GoogleCallback /></Suspense>
    </main>
  );
}
