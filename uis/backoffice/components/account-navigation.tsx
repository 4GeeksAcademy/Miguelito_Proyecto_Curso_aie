"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { logout } from "../../../packages/shared/http-client";
import "../../../packages/shared/account.css";

export function AccountNavigation() {
  const router = useRouter();
  function signOut() {
    logout();
    router.replace("/login");
    router.refresh();
  }

  return (
    <nav className="account-nav" aria-label="Cuenta">
      <Link href="/account/profile">Mi perfil</Link>
      <Link href="/account/change-password">Cambiar contraseña</Link>
      <button type="button" onClick={signOut}>Cerrar sesión</button>
    </nav>
  );
}