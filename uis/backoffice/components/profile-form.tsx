"use client";

import { useEffect, useState, type FormEvent } from "react";
import { createProfileClient } from "../../../packages/shared/profile-client";
import "../../../packages/shared/account.css";

const profile = createProfileClient(typeof window === "undefined" ? "http://localhost:8000" : `${window.location.origin}/api/healthcore`);

export function ProfileForm() {
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [email, setEmail] = useState("");
  const [hasProfile, setHasProfile] = useState(false);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [address, setAddress] = useState("");
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    let active = true;
    profile.getCurrentUser().then((user) => {
      if (!active || !user) return;
      setEmail(user.email);
      setHasProfile(user.profile !== null);
      setName(user.profile?.name ?? "");
      setPhone(user.profile?.phone ?? "");
      setAddress(user.profile?.address ?? "");
      if (!user.profile) setError("No se encontró tu perfil. Contacta con el administrador.");
      setLoading(false);
    }).catch(() => {
      if (active) {
        setError("No se pudo cargar el perfil. Comprueba tu conexión e inténtalo de nuevo.");
        setLoading(false);
      }
    });
    return () => { active = false; };
  }, [attempt]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving || !hasProfile) return;
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const saved = await profile.updateProfile({ name: name.trim() || null, phone: phone.trim() || null, address: address.trim() || null });
      if (saved) setSuccess("Los cambios se guardaron correctamente.");
    } catch (cause) {
      setError(cause instanceof TypeError ? "No se pudo conectar con el servicio. Inténtalo de nuevo." : cause instanceof Error ? cause.message : "No se pudo guardar el perfil.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="profile-content" aria-busy={loading || saving}>
      <h1>Mi perfil</h1>
      <p className="profile-description">Consulta y actualiza tus datos de contacto.</p>
      {loading ? <p role="status">Cargando perfil...</p> : email ? (
        <form className="profile-form" onSubmit={save}>
          <label className="profile-field">Correo electrónico<input type="email" value={email} readOnly /></label>
          <label className="profile-field">Nombre<input autoComplete="name" value={name} onChange={(event) => setName(event.target.value)} disabled={saving || !hasProfile} /></label>
          <label className="profile-field">Teléfono<input type="tel" autoComplete="tel" value={phone} onChange={(event) => setPhone(event.target.value)} disabled={saving || !hasProfile} /></label>
          <label className="profile-field">Dirección<input autoComplete="street-address" value={address} onChange={(event) => setAddress(event.target.value)} disabled={saving || !hasProfile} /></label>
          {error && <p className="profile-error" role="alert">{error}</p>}
          {success && <p className="profile-success" role="status">{success}</p>}
          <div className="profile-actions"><button className="profile-save" type="submit" disabled={saving || !hasProfile}>{saving ? "Guardando..." : "Guardar cambios"}</button></div>
        </form>
      ) : <><p className="profile-error" role="alert">{error}</p><div className="profile-actions"><button className="profile-save" type="button" onClick={() => { setError(""); setLoading(true); setAttempt((value) => value + 1); }}>Reintentar</button></div></>}
    </div>
  );
}