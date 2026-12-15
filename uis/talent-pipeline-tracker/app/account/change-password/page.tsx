import Link from "next/link";
import { AccountNavigation } from "@/components/account-navigation";
import { ChangePasswordForm } from "@/components/change-password-form";

export default function ChangePasswordPage() {
  return (
    <main className="workspace">
      <aside className="sidebar">
        <Link className="brand" href="/" aria-label="HealthCore, inicio">
          <span className="brand-mark">H</span><span className="brand-name">HealthCore</span>
        </Link>
        <div className="sidebar-section-label">TALENTO</div>
        <Link className="sidebar-link" href="/"><span className="sidebar-link-indicator" />Candidaturas</Link>
        <AccountNavigation />
        <div className="sidebar-footer"><span className="sidebar-footer-label">RED CLÍNICA</span><strong>12 sedes</strong><span>Estados Unidos · Reino Unido</span></div>
      </aside>
      <section className="main-panel">
        <header className="topbar"><div className="breadcrumb">HealthCore <span>/</span> <Link href="/account/profile">Mi perfil</Link> <span>/</span> Cambiar contraseña</div></header>
        <ChangePasswordForm />
      </section>
    </main>
  );
}
