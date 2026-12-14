import Link from "next/link";
import { AccountNavigation } from "@/components/account-navigation";
import { ProfileForm } from "@/components/profile-form";

export default function ProfilePage() {
  return (
    <main className="workspace">
      <aside className="sidebar">
        <Link className="brand" href="/" aria-label="HealthCore, inicio">
          <span className="brand-mark">H</span><span className="brand-name">HealthCore</span>
        </Link>
        <div className="sidebar-section-label">TALENTO</div>
        <Link className="sidebar-link sidebar-link-active" href="/"><span className="sidebar-link-indicator" />Candidaturas</Link>
        <AccountNavigation />
        <div className="sidebar-footer"><span className="sidebar-footer-label">RED CLÍNICA</span><strong>12 sedes</strong><span>Estados Unidos · Reino Unido</span></div>
      </aside>
      <section className="main-panel">
        <header className="topbar"><div className="breadcrumb">HealthCore <span>/</span> Mi perfil</div></header>
        <ProfileForm />
      </section>
    </main>
  );
}