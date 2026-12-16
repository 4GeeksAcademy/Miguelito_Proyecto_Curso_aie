import Link from "next/link";
import { ChangePasswordForm } from "../../../components/change-password-form";

export default function ChangePasswordPage() {
  return (
    <>
      <header className="topbar"><div>HealthCore <span>/</span> <Link href="/account/profile">Mi perfil</Link> <span>/</span> Cambiar contraseña</div></header>
      <ChangePasswordForm />
    </>
  );
}
