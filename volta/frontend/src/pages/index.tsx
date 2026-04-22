import Link from "next/link";

const apiBase = process.env.NEXT_PUBLIC_API_BASE ?? "http://127.0.0.1:8000";

export default function Home() {
  return (
    <main style={{ fontFamily: "system-ui, sans-serif", padding: "2rem", maxWidth: 560 }}>
      <h1>Volta</h1>
      <p style={{ color: "var(--muted, #8b9cb3)" }}>
        API base: <code>{apiBase}</code>
      </p>
      <p>
        <Link href="/conversation" style={{ color: "var(--accent, #3d8bfd)" }}>
          Open conversation screen →
        </Link>
      </p>
      <p>
        <Link href="/room" style={{ color: "var(--accent, #3d8bfd)" }}>
          Room mode (Phase 13) →
        </Link>
      </p>
      <p>
        <Link href="/settings" style={{ color: "var(--accent, #3d8bfd)" }}>
          Settings &amp; health (Phase 14) →
        </Link>
      </p>
      <p>
        <Link href="/sessions" style={{ color: "var(--accent, #3d8bfd)" }}>
          Sessions admin (Phase 14) →
        </Link>
      </p>
      <p>
        <Link href="/knowledge" style={{ color: "var(--accent, #3d8bfd)" }}>
          Knowledge base (Phase 14) →
        </Link>
      </p>
    </main>
  );
}
