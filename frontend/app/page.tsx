"use client";
import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { getToken, isAdmin } from "@/lib/api";

export default function Home() {
  const router = useRouter();

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    router.replace(isAdmin() ? "/admin" : "/chat");
  }, [router]);

  return (
    <div className="min-h-screen flex items-center justify-center">
      <div className="w-8 h-8 border-2 border-[var(--accent)] border-t-transparent rounded-full spinner" />
    </div>
  );
}
