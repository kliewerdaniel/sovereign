import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "SOVEREIGN",
  description: "Self-owned local-first AI orchestration. No cloud. No telemetry.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-[#0a0a0a] text-[#ededed]">
        <nav className="border-b border-gray-800 px-6 py-3">
          <div className="max-w-7xl mx-auto flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className="text-xl font-bold text-sovereign-500">SOVEREIGN</span>
              <span className="text-xs text-gray-500">v1.0.0</span>
            </div>
            <div className="flex items-center gap-6 text-sm">
              <a href="/" className="hover:text-sovereign-400 transition-colors">Chat</a>
              <a href="/personas" className="hover:text-sovereign-400 transition-colors">Personas</a>
              <a href="/knowledge" className="hover:text-sovereign-400 transition-colors">Knowledge</a>
              <a href="/audit" className="hover:text-sovereign-400 transition-colors">Audit</a>
              <a href="/specgen" className="hover:text-sovereign-400 transition-colors">SpecGen</a>
            </div>
          </div>
        </nav>
        <main className="max-w-7xl mx-auto px-6 py-6">
          {children}
        </main>
      </body>
    </html>
  );
}