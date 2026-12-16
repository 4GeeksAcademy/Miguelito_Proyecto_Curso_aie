"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createAuthClient } from "../../../packages/shared/auth-client";
import "../../../packages/shared/auth.css";

const auth = createAuthClient(typeof window === "undefined" ? "http://localhost:8000" : `${window.location.origin}/api/healthcore`);

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const [checking, setChecking] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [passwordResetSuccess, setPasswordResetSuccess] = useState(false);
  const registering = mode === "register";

  useEffect(() => {
    const resetSuccess = new URLSearchParams(window.location.search).get("password-reset") === "success";
    // Browser URL state is only available after hydration; update it after mount.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setPasswordResetSuccess(resetSuccess);
    let active = true;
    auth.hasValidSession().then((valid) => {
      if (!active) return;
      if (valid && !resetSuccess) router.replace("/");
      else setChecking(false);
    }).catch(() => {
      if (active) {
        setError("No se pudo comprobar la sesión. Comprueba tu conexión e inténtalo de nuevo.");
        setChecking(false);
      }
    });
    return () => { active = false; };
  }, [router]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;
    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "").trim();
    const password = String(form.get("password") ?? "");
    const name = String(form.get("name") ?? "").trim();
    const phone = String(form.get("phone") ?? "").trim();
    const address = String(form.get("address") ?? "").trim();
    setError("");
    setSubmitting(true);
    try {
      if (registering) await auth.register({ email, password, ...(name && { name }), ...(phone && { phone }), ...(address && { address }) });
      else await auth.login(email, password);
      router.replace("/");
      router.refresh();
    } catch (cause) {
      setError(cause instanceof TypeError ? "No se pudo conectar con el servicio. Inténtalo de nuevo." : cause instanceof Error ? cause.message : "Ha ocurrido un error. Inténtalo de nuevo.");
      setSubmitting(false);
    }
  }

  return (
    <div className="auth-page">
      <Link className="auth-brand" href="/"><span className="auth-brand-mark">H</span> HealthCore</Link>
      <section className="auth-content" aria-busy={checking || submitting}>
        <p className="auth-eyebrow">HEALTHCORE · OPERACIONES</p>
        <h1>{registering ? "Crear cuenta" : "Iniciar sesión"}</h1>
        <p className="auth-intro">{registering ? "Crea tu cuenta para acceder a HealthCore." : "Accede a tu cuenta de HealthCore."}</p>
        {!registering && passwordResetSuccess && <p className="auth-success" role="status">Tu contraseña se actualizó correctamente. Ya puedes iniciar sesión.</p>}
        {checking ? <p role="status">Comprobando sesión...</p> : (
          <form className="auth-form" onSubmit={submit}>
            <label className="auth-field">Correo electrónico<input name="email" type="email" autoComplete="email" required /></label>
            <label className="auth-field">Contraseña<input name="password" type="password" autoComplete={registering ? "new-password" : "current-password"} required /></label>
            {!registering && <p className="auth-forgot"><Link href="/forgot-password">¿Olvidaste tu contraseña?</Link></p>}
            {registering && <>
              <label className="auth-field">Nombre <span>Opcional</span><input name="name" autoComplete="name" /></label>
              <label className="auth-field">Teléfono <span>Opcional</span><input name="phone" type="tel" autoComplete="tel" /></label>
              <label className="auth-field">Dirección <span>Opcional</span><input name="address" autoComplete="street-address" /></label>
            </>}
            {error && <p className="auth-error" role="alert">{error}</p>}
            <button className="auth-submit" type="submit" disabled={submitting}>{submitting ? "Espera un momento..." : registering ? "Crear cuenta" : "Iniciar sesión"}</button>
          </form>
        )}
        {!checking && <p className="auth-switch">{registering ? "¿Ya tienes una cuenta? " : "¿No tienes cuenta? "}<Link href={registering ? "/login" : "/register"}>{registering ? "Inicia sesión" : "Crear cuenta"}</Link></p>}
      </section>
    </div>
  );
}