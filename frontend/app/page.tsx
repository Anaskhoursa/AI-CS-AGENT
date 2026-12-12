'use client';
import { useEffect, useState } from 'react';

export default function Home() {
  const [health, setHealth] = useState<string>('checking...');

  useEffect(() => {
    fetch(`${process.env.NEXT_PUBLIC_API_URL}/health`)
      .then((r) => r.json())
      .then((d) => setHealth(`backend: ${d.status} (${d.env})`))
      .catch(() => setHealth('backend: unreachable'));
  }, []);

  return (
    <main className="min-h-screen flex flex-col items-center justify-center gap-4">
      <h1 className="text-3xl font-semibold">AI Customer Support Agent</h1>
      <p className="text-gray-600">Phase 0 — foundation online</p>
      <code className="bg-white border rounded px-3 py-1 text-sm">{health}</code>
    </main>
  );
}