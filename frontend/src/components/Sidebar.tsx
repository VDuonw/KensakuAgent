"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ClipboardList,
  FileText,
  LogOut,
  Menu,
  MessageSquare,
  ShieldCheck,
  Ticket,
  X,
} from "lucide-react";
import { useState } from "react";

import { clearAuth } from "@/lib/auth";
import { LanguageToggle, useLanguage } from "@/lib/i18n";
import type { User } from "@/types";

interface SidebarProps {
  user: User;
}

export function Sidebar({ user }: SidebarProps) {
  const pathname = usePathname();
  const router = useRouter();
  const { t } = useLanguage();
  const [mobileOpen, setMobileOpen] = useState(false);

  const navItems = [
    { href: "/chat", label: t.nav.chat, icon: MessageSquare },
    { href: "/documents", label: t.nav.documents, icon: FileText },
    { href: "/nippou", label: t.nav.nippou, icon: ClipboardList },
    { href: "/tickets", label: t.nav.tickets, icon: Ticket },
  ];

  const handleLogout = () => {
    clearAuth();
    router.push("/login");
  };

  const navContent = (
    <div className="flex h-full flex-col justify-between bg-slate-900 text-slate-100">
      <div>
        <div className="flex items-center justify-between border-b border-slate-800 px-4 py-4">
          <Link href="/chat" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-600 text-white">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-white">KensakuAgent</p>
              <p className="text-[11px] text-slate-400">{t.brandSubtitle}</p>
            </div>
          </Link>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="rounded-md p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label={t.nav.closeNav}
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="space-y-1 p-3">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = pathname.startsWith(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-indigo-600 text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-800 hover:text-white"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-slate-800 p-3">
        <div className="mb-3 rounded-lg bg-slate-800/70 p-3">
          <p className="truncate text-sm font-semibold text-white">{user.full_name}</p>
          <p className="truncate text-xs text-slate-400">{user.email}</p>
          <div className="mt-2 flex flex-wrap gap-1.5">
            <span className="rounded bg-indigo-500/20 px-2 py-0.5 text-[11px] font-medium text-indigo-300">
              {user.role}
            </span>
            <span className="rounded bg-emerald-500/20 px-2 py-0.5 text-[11px] font-medium text-emerald-300">
              {user.department}
            </span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <LanguageToggle variant="dark" />
          <button
            type="button"
            onClick={handleLogout}
            className="flex flex-1 items-center justify-center gap-2 rounded-lg border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-300 transition-colors hover:bg-slate-800 hover:text-white"
          >
            <LogOut className="h-4 w-4" />
            <span>{t.nav.logout}</span>
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <div className="flex items-center justify-between border-b border-slate-200 bg-white px-4 py-3 lg:hidden">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-indigo-600" />
          <span className="font-bold text-slate-900">KensakuAgent</span>
        </div>
        <div className="flex items-center gap-2">
          <LanguageToggle variant="light" />
          <button
            type="button"
            onClick={() => setMobileOpen(true)}
            className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100"
            aria-label={t.nav.openNav}
          >
            <Menu className="h-5 w-5" />
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="w-72 max-w-[85vw]">{navContent}</div>
          <div
            className="flex-1 bg-slate-950/50"
            onClick={() => setMobileOpen(false)}
            aria-hidden="true"
          />
        </div>
      )}

      <aside className="hidden w-64 shrink-0 lg:block">{navContent}</aside>
    </>
  );
}
