"use client";

import { useState, type FormEvent } from "react";
import { createApiClient } from "../../../packages/shared/http-client";

const api = createApiClient(
  typeof window === "undefined" ? "http://localhost:8000" : `${window.location.origin}/api/healthcore`,
);
const MIN_PASSWORD_LENGTH = 8;

export function ChangePasswordForm() {
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;

    const form = event.currentTarget;
    const values = new FormData(form);
    const currentPassword = String(values.get("current_password") ?? "");
    const newPassword = String(values.get("new_password") ?? "");
    const confirmation = String(values.get("confirm_password") ?? "");

    setError("");
    setSuccess("");
    if (newPassword.length < MIN_PASSWORD_LENGTH) {
      setError(`La nueva contraseña debe tener al menos ${MIN_PASSWORD_LENGTH} caracteres.`);
      return;
    }
    if (newPassword !== confirmation) {
      setError("La nueva contraseña y su confirmación no coinciden.");
      return;
    }
    if (newPassword === currentPassword) {
      setError("La nueva contraseña debe ser distinta de la contraseña actual.");
      return;
    }

    setSaving(true);
    try {
      const response = await api("/auth/change-password", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      if (response.status === 401) return;
      if (!response.ok) {
        const message = await readError(response);
        setError(response.status === 400 ? message : `No se pudo cambiar la contraseña. ${message}`);
        return;
      }
      form.reset();
      setSuccess("Tu contraseña se cambió correctamente.");
    } catch {
      setError("No se pudo conectar con el servicio. Comprueba tu conexión e inténtalo de nuevo.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="profile-content" aria-busy={saving}>
      <h1>Cambiar contraseña</h1>
      <p className="profile-description">Confirma tu contraseña actual y elige una nueva de al menos {MIN_PASSWORD_LENGTH} caracteres.</p>
      <form className="profile-form" onSubmit={changePassword}>
        <label className="profile-field">Contraseña actual<input name="current_password" type="password" autoComplete="current-password" required disabled={saving} /></label>
        <label className="profile-field">Nueva contraseña<input name="new_password" type="password" autoComplete="new-password" required minLength={MIN_PASSWORD_LENGTH} disabled={saving} /></label>
        <label className="profile-field">Confirmar nueva contraseña<input name="confirm_password" type="password" autoComplete="new-password" required minLength={MIN_PASSWORD_LENGTH} disabled={saving} /></label>
        {error && <p className="profile-error" role="alert">{error}</p>}
        {success && <p className="profile-success" role="status">{success}</p>}
        <div className="profile-actions"><button className="profile-save" type="submit" disabled={saving}>{saving ? "Guardando..." : "Cambiar contraseña"}</button></div>
      </form>
    </section>
  );
}

async function readError(response: Response): Promise<string> {
  try {
    const body = await response.json() as { detail?: unknown; message?: unknown };
    if (typeof body.detail === "string") return body.detail;
    if (typeof body.message === "string") return body.message;
  } catch {
    // Use a clear generic message when the server response is not JSON.
  }
  return "Revisa los datos e inténtalo de nuevo.";
}
