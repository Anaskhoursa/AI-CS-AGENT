export default function TypingIndicator() {
  return (
    <div className="flex gap-3 animate-fade-in">
      <div className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-semibold shrink-0 bg-gradient-to-br from-[var(--accent)] to-purple-500 text-white">
        A
      </div>
      <div className="px-4 py-3 rounded-2xl rounded-tl-sm bg-[var(--surface)] border border-[var(--border)]">
        <div className="flex gap-1.5">
          <span className="w-2 h-2 rounded-full bg-[var(--text-muted)] typing-dot" />
          <span className="w-2 h-2 rounded-full bg-[var(--text-muted)] typing-dot" />
          <span className="w-2 h-2 rounded-full bg-[var(--text-muted)] typing-dot" />
        </div>
      </div>
    </div>
  );
}
