"use client";

import { useEffect, useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { createApiClient } from "../../../packages/shared/http-client";
import "../../../packages/shared/auth.css";

const api = createApiClient(
  typeof window === "undefined" ? "http://localhost:8000" : `${window.location.origin}/api/healthcore`,
);

export function ForgotPasswordForm({ appLabel }: { appLabel: string }) {
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting || submitted) return;

    const form = new FormData(event.currentTarget);
    const email = String(form.get("email") ?? "").trim();
    setSubmitting(true);
    try {
      await api("/auth/forgot-password", {
        method: "POST",
        protected: false,
        redirectOnUnauthorized: false,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      });
    } catch {
      // Keep the result neutral even when the request cannot be completed.
    } finally {
      setSubmitting(false);
      setSubmitted(true);
    }
  }

  return (
    <main className="auth-page">
      <Link className="auth-brand" href="/"><span className="auth-brand-mark">H</span> HealthCore</Link>
      <section className="auth-content" aria-busy={submitting}>
        <p className="auth-eyebrow">HEALTHCORE · {appLabel}</p>
        <h1>Recuperar contraseña</h1>
        <p className="auth-intro">Indica el correo asociado a tu cuenta y te enviaremos instrucciones para restablecerla.</p>
        {submitted ? (
          <p className="auth-success" role="status">Si esa dirección está registrada, recibirás un enlace en breve.</p>
        ) : (
          <form className="auth-form" onSubmit={submit}>
            <fieldset className="auth-form-fields" disabled={submitting}>
              <label className="auth-field">Correo electrónico<input name="email" type="email" autoComplete="email" required /></label>
            </fieldset>
            <button className="auth-submit" type="submit" disabled={submitting || submitted}>
              {submitting ? "Enviando..." : "Enviar instrucciones"}
            </button>
          </form>
        )}
        <p className="auth-switch"><Link href="/login">Volver a iniciar sesión</Link></p>
      </section>
    </main>
  );
}

export function ResetPasswordForm({ appLabel }: { appLabel: string }) {
  const router = useRouter();
  const [token, setToken] = useState<string | null | undefined>(undefined);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setToken(new URLSearchParams(window.location.search).get("token"));
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (submitting) return;

    const form = new FormData(event.currentTarget);
    const newPassword = String(form.get("new_password") ?? "");
    const confirmation = String(form.get("confirm_password") ?? "");
    if (newPassword !== confirmation) {
      setError("Las contraseñas no coinciden. Revísalas e inténtalo de nuevo.");
      return;
    }
    if (!token) {
      setError("El enlace no contiene un token de recuperación válido.");
      return;
    }

    setError("");
    setSubmitting(true);
    try {
      const response = await api("/auth/reset-password", {
        method: "POST",
        protected: false,
        redirectOnUnauthorized: false,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, new_password: newPassword }),
      });
      if (!response.ok) throw new Error(await getResetError(response));
      router.replace("/login?password-reset=success");
      router.refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "No se pudo restablecer la contraseña.");
      setSubmitting(false);
    }
  }

  return (
    <main className="auth-page">
      <Link className="auth-brand" href="/"><span className="auth-brand-mark">H</span> HealthCore</Link>
      <section className="auth-content" aria-busy={token === undefined || submitting}>
        <p className="auth-eyebrow">HEALTHCORE · {appLabel}</p>
        <h1>Crear nueva contraseña</h1>
        <p className="auth-intro">Elige una contraseña nueva para volver a acceder a tu cuenta.</p>
        {token === undefined ? <p role="status">Comprobando el enlace...</p> : !token ? (
          <div>
            <p className="auth-error" role="alert">Falta el token de recuperación. Solicita un enlace nuevo para continuar.</p>
            <p className="auth-switch"><Link href="/forgot-password">Solicitar otro enlace</Link></p>
          </div>
        ) : (
          <form className="auth-form" onSubmit={submit}>
            <fieldset className="auth-form-fields" disabled={submitting}>
              <label className="auth-field">Nueva contraseña<input name="new_password" type="password" autoComplete="new-password" required /></label>
              <label className="auth-field">Confirmar contraseña<input name="confirm_password" type="password" autoComplete="new-password" required /></label>
            </fieldset>
            {error && <p className="auth-error" role="alert">{error} <Link href="/forgot-password">Solicitar un enlace nuevo</Link></p>}
            <button className="auth-submit" type="submit" disabled={submitting}>{submitting ? "Guardando..." : "Restablecer contraseña"}</button>
          </form>
        )}
        <p className="auth-switch"><Link href="/login">Volver a iniciar sesión</Link></p>
      </section>
    </main>
  );
}

async function getResetError(response: Response): Promise<string> {
  try {
    const body = await response.json() as { detail?: unknown };
    if (typeof body.detail === "string" && body.detail.trim()) return body.detail;
  } catch {
    // Use the standard link error when the response has no JSON body.
  }
  return "El enlace no es válido, ha caducado o ya se utilizó.";
}
