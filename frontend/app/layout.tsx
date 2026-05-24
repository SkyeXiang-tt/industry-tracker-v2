import "./globals.css";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Industry Tracker v2",
  description: "基于国家政策的产业机会跟踪平台",
};

const NAV = [
  { href: "/", label: "看板" },
  { href: "/signals", label: "信号流" },
  { href: "/industries", label: "产业管理" },
  { href: "/runs", label: "采集记录" },
];

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="zh-CN">
      <body className="min-h-screen font-sans">
        <header className="border-b border-ink-300/60 bg-white">
          <div className="mx-auto max-w-7xl px-6 py-4 flex items-center justify-between">
            <div>
              <div className="text-lg font-semibold text-ink-900">Industry Tracker v2</div>
              <div className="text-xs text-ink-500">国家政策驱动的产业机会跟踪平台</div>
            </div>
            <nav className="flex gap-1">
              {NAV.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className="px-3 py-1.5 text-sm rounded-md text-ink-700 hover:bg-accent-soft hover:text-accent"
                >
                  {item.label}
                </Link>
              ))}
            </nav>
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-6 py-6">{children}</main>
      </body>
    </html>
  );
}
