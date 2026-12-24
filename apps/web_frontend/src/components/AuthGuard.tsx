"use client";

// src/components/AuthGuard.tsx
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/lib/auth";

// Hides pages from logged-out users. The API enforces the real access control.
export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const accessToken = useAuthStore((state) => state.accessToken);

  // The server has no sessionStorage, so decide only after the first render
  const [isMounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);

  useEffect(() => {
    if (isMounted && !accessToken) router.replace("/login");
  }, [isMounted, accessToken, router]);

  if (!isMounted || !accessToken) return null;
  return <>{children}</>;
}
