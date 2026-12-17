"use client";
import { useState, Suspense } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import { login, setAuth, isAdmin } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setLoading(true);
    try {
      const res = await login(username.trim(), password);
      setAuth(res);
      const next = params.get("next");
      if (next) router.replace(next);
      else router.replace(isAdmin() ? "/admin" : "/chat");
    } catch (err: any) {
      setError(err?.message || "Login failed");
    } finally {
      setLoading(false);
    }
  };

  const quickFill = (u: string) => {
    setUsername(u);
    setPassword("AtlasPass123!");
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-gradient-to-br from-[var(--bg)] via-[var(--accent-soft)]/30 to-[var(--bg)]">
      <div className="w-full max-w-md animate-fade-in">
        <div className="text-center mb-8">
          <div className="w-14 h-14 mx-auto rounded-2xl bg-gradient-to-br from-[var(--accent)] to-purple-500 flex items-center justify-center text-white text-2xl font-bold shadow-lg mb-4">
            A
          </div>
          <h1 className="text-2xl font-bold text-[var(--text)]">
            Atlas Support
          </h1>
          <p className="text-sm text-[var(--text-muted)] mt-1">
            AI Customer Support & Operations
          </p>
        </div>

        <div className="card p-6 shadow-[var(--shadow-lg)]">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium mb-1.5 text-[var(--text)]">
                Email
              </label>
              <input
                type="email"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="input"
                placeholder="you@example.ma"
                required
                autoFocus
              />
            </div>
            <div>
              <label className="block text-sm font-medium mb-1.5 text-[var(--text)]">
                Password
              </label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="input"
                placeholder="••••••••"
                required
              />
            </div>

            {error && (
              <div className="p-3 rounded-lg bg-[var(--danger-soft)] text-[var(--danger)] text-sm animate-fade-in">
                {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="btn-primary w-full"
            >
              {loading ? (
                <>
                  <span className="w-4 h-4 border-2 border-white border-t-transparent rounded-full spinner" />
                  Signing in…
                </>
              ) : (
                "Sign in"
              )}
            </button>
          </form>

          <div className="mt-6 pt-5 border-t border-[var(--border)]">
            <p className="text-xs text-[var(--text-muted)] mb-2.5 text-center">
              Demo accounts (password: <code className="px-1.5 py-0.5 rounded bg-[var(--surface-2)]">AtlasPass123!</code>)
            </p>
            <div className="grid grid-cols-2 gap-2">
              <button
                type="button"
                onClick={() => quickFill("salma.bennani@example.ma")}
                className="text-xs px-3 py-2 rounded-lg bg-[var(--surface-2)] hover:bg-[var(--border)] transition-colors text-[var(--text)]"
              >
                Customer (Darija)
              </button>
              <button
                type="button"
                onClick={() => quickFill("claire.dubois@example.com")}
                className="text-xs px-3 py-2 rounded-lg bg-[var(--surface-2)] hover:bg-[var(--border)] transition-colors text-[var(--text)]"
              >
                Customer (EN)
              </button>
              <button
                type="button"
                onClick={() => quickFill("ops.admin@atlas-store.ma")}
                className="text-xs px-3 py-2 rounded-lg bg-[var(--accent-soft)] hover:opacity-80 transition-opacity text-[var(--accent)] font-medium col-span-2"
              >
                Admin (Ops Lead)
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={<div className="min-h-screen" />}>
      <LoginForm />
    </Suspense>
  );
}
