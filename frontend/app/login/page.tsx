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

  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-[var(--bg)]">
      <div className="w-full max-w-sm">
        <div className="mb-8">
          <div className="w-10 h-10 rounded-lg bg-[var(--accent)] flex items-center justify-center text-[var(--surface)] font-semibold text-lg mb-4">
            A
          </div>
          <h1 className="text-xl font-semibold text-[var(--text)]">
            Atlas Support
          </h1>
          <p className="text-sm text-[var(--text-muted)] mt-1">
            Sign in to continue
          </p>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-[var(--text)] mb-1.5">
              Email
            </label>
            <input
              type="email"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="input"
              placeholder="you@example.com"
              autoComplete="username"
              required
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-[var(--text)] mb-1.5">
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="input"
              placeholder="••••••••"
              autoComplete="current-password"
              required
            />
          </div>

          {error && (
            <div className="p-3 rounded-md bg-[var(--danger-soft)] text-[var(--danger)] text-sm">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="btn-primary w-full"
          >
            {loading ? (
              <span className="w-4 h-4 border-2 border-[var(--surface)] border-t-transparent rounded-full spinner" />
            ) : (
              "Sign in"
            )}
          </button>
        </form>

        <div className="mt-6 pt-6 border-t border-[var(--border)]">
          <p className="text-xs text-[var(--text-muted)] mb-2">
            Demo accounts (password: AtlasPass123!)
          </p>
          <div className="space-y-1">
            {[
              { label: "Customer", email: "salma.bennani@example.ma" },
              { label: "Admin", email: "ops.admin@atlas-store.ma" },
            ].map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setUsername(acc.email);
                  setPassword("AtlasPass123!");
                }}
                className="w-full text-left text-xs px-2 py-1.5 rounded text-[var(--text-muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)] transition-colors"
              >
                <span className="font-medium">{acc.label}:</span> {acc.email}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginForm />
    </Suspense>
  );
}
