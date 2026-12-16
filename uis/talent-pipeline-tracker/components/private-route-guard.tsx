"use client";

import { useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";
import { createAuthClient } from "../../../packages/shared/auth-client";

const PUBLIC_PATHS = new Set(["/login", "/register", "/forgot-password", "/reset-password"]);
const auth = createAuthClient(typeof window === "undefined" ? "http://localhost:8000" : `${window.location.origin}/api/healthcore`);

export function PrivateRouteGuard({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const isPublic = PUBLIC_PATHS.has(pathname);
  const [authorizedPath, setAuthorizedPath] = useState<string | null>(isPublic ? pathname : null);

  useEffect(() => {
    if (isPublic) {
      return;
    }
    let active = true;
    auth.hasValidSession().then((valid) => {
      if (!active) return;
      if (valid) {
        setAuthorizedPath(pathname);
        return;
      }
      router.replace("/login");
    }).catch(() => {
      if (active) router.replace("/login");
    });
    return () => { active = false; };
  }, [isPublic, pathname, router]);

  if (!isPublic && authorizedPath !== pathname) {
    return <main className="auth-page" aria-busy="true"><p role="status">Comprobando sesión...</p></main>;
  }
  return <>{children}</>;
}