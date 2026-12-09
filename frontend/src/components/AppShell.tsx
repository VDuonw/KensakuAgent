"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { Sidebar } from "@/components/Sidebar";
import { getMeApi } from "@/lib/api";
import { getStoredUser, getToken, setAuth } from "@/lib/auth";
import type { User } from "@/types";

interface AppShellProps {
  children: (user: User) => React.ReactNode;
}

export function AppShell({ children }: AppShellProps) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.replace("/login");
      return;
    }

    const cached = getStoredUser();
    if (cached) {
      setUser(cached);
    }

    getMeApi()
      .then((freshUser) => {
        setAuth(token, freshUser);
        setUser(freshUser);
      })
      .catch(() => {
        // apiFetch handles 401 redirect
      })
      .finally(() => setChecking(false));
  }, [router]);

  if (checking && !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 text-slate-500">
        <Loader2 className="h-6 w-6 animate-spin text-indigo-600" />
      </div>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <div className="flex min-h-screen flex-col bg-slate-50 lg:h-screen lg:flex-row lg:overflow-hidden">
      <Sidebar user={user} />
      <main className="flex-1 overflow-y-auto">{children(user)}</main>
    </div>
  );
}
