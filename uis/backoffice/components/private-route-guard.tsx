"use client";

import { useEffect, useState, type ReactNode } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { createAuthClient } from "../../../packages/shared/auth-client";
import { AccountNavigation } from "./account-navigation";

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
  if (isPublic) return <>{children}</>;
  return <div className="shell">
    <aside className="sidebar">
      <Link className="brand" href="/"><span className="brand-mark">H</span><span>HealthCore</span></Link>
      <p className="nav-label">OPERACIONES</p>
      <Link className="nav-link" href="/incidents">Gestor de incidencias</Link>
      <Link className="nav-link nav-link-secondary" href="/incidents/analyzer">Analizador CSV</Link>
      <Link className="nav-link" href="/suppliers">Proveedores</Link>
      <AccountNavigation />
      <div className="side-context"><span /> Datos sintéticos y agregados</div>
      <div className="side-footer"><strong>12 sedes</strong><br />Estados Unidos · Reino Unido</div>
    </aside>
    <main className="main-panel">{children}</main>
  </div>;
}