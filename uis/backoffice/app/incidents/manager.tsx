"use client";

import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import { createApiClient } from "../../../../packages/shared/http-client";

type IncidentStatus = "open" | "in_progress" | "resolved" | "discarded";
type IncidentOrigin = "customer" | "branch" | "internal";
type Incident = {
  id: string;
  title: string;
  description: string;
  category: string;
  status: IncidentStatus;
  origin: IncidentOrigin;
  branch: string;
  created_at: string;
  updated_at: string;
  external_id: string | null;
};
type Summary = {
  total: number;
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  by_origin: Record<string, number>;
  by_branch: Record<string, number>;
};
type FieldErrors = Partial<Record<"title" | "description" | "category" | "origin" | "branch", string>>;
type IncidentDraft = Pick<Incident, "title" | "description" | "category" | "origin" | "branch">;

const api = createApiClient(typeof window === "undefined" ? "http://localhost:3000" : window.location.origin);

// Keys and labels follow the HealthCore incident catalog and reference dataset.
const CATEGORIES = [
  "queja_atencion",
  "solicitud_cita",
  "solicitud_documentacion",
  "fallo_facturacion",
  "fallo_operativo",
] as const;
const ORIGINS: IncidentOrigin[] = ["customer", "branch", "internal"];
const STATUSES: IncidentStatus[] = ["open", "in_progress", "resolved", "discarded"];
const BRANCHES = [
  { value: "central", label: "Central" },
  { value: "US-TX-01", label: "US-TX-01" },
  { value: "US-FL-01", label: "US-FL-01" },
  { value: "US-GA-01", label: "US-GA-01" },
  { value: "UK-LON-01", label: "UK-LON-01" },
  { value: "UK-MAN-01", label: "UK-MAN-01" },
] as const;
const ALLOWED_TRANSITIONS: Record<IncidentStatus, IncidentStatus[]> = {
  open: ["in_progress", "discarded"],
  in_progress: ["resolved", "discarded"],
  resolved: [],
  discarded: [],
};
const EMPTY_DRAFT: IncidentDraft = {
  title: "",
  description: "",
  category: "",
  origin: "customer",
  branch: "",
};

async function readResponse<T>(response: Response): Promise<T> {
  return response.json() as Promise<T>;
}

function friendlyApiMessage(payload: unknown, fallback: string): string {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail?: unknown }).detail;
    if (typeof detail === "string") {
      if (detail.toLowerCase().includes("no se encontró")) return "No se encontró la incidencia solicitada.";
      if (detail.toLowerCase().includes("transición") || detail.toLowerCase().includes("estado final")) return detail;
      return fallback;
    }
  }
  return fallback;
}

function caughtMessage(cause: unknown, fallback: string): string {
  // Browser fetch TypeErrors expose implementation details such as "Failed to fetch".
  if (cause instanceof TypeError) return fallback;
  return cause instanceof Error ? cause.message : fallback;
}

function statusLabel(status: string): string {
  return status;
}

function categoryLabel(category: string): string {
  return category;
}

function branchLabel(branch: string): string {
  return BRANCHES.find((option) => option.value === branch)?.label ?? branch;
}

function CountCard({ title, counts, label }: { title: string; counts: Record<string, number>; label: (key: string) => string }) {
  const entries = Object.entries(counts).sort(([a], [b]) => a.localeCompare(b));
  return (
    <section className="card incident-count-card">
      <div className="card-heading"><h3>{title}</h3><span>{entries.length} tipos</span></div>
      {entries.length === 0 ? <p className="empty">Sin registros todavía.</p> : (
        <dl className="count-list">
          {entries.map(([key, count]) => <div key={key}><dt>{label(key)}</dt><dd>{count}</dd></div>)}
        </dl>
      )}
    </section>
  );
}

function parseFieldErrors(payload: unknown): FieldErrors {
  if (!payload || typeof payload !== "object" || !("detail" in payload)) return {};
  const detail = (payload as { detail?: { errors?: Array<{ field?: string; message?: string }> } }).detail;
  const errors: FieldErrors = {};
  for (const error of detail?.errors ?? []) {
    if (error.field && error.message && ["title", "description", "category", "origin", "branch"].includes(error.field)) {
      errors[error.field as keyof FieldErrors] = error.message;
    }
  }
  return errors;
}

export default function IncidentManager() {
  const [draft, setDraft] = useState<IncidentDraft>(EMPTY_DRAFT);
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const [incidents, setIncidents] = useState<Incident[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [originFilter, setOriginFilter] = useState("");
  const [branchFilter, setBranchFilter] = useState("");
  const [busyIds, setBusyIds] = useState<string[]>([]);
  const [listNotice, setListNotice] = useState("");

  const [summary, setSummary] = useState<Summary | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [summaryError, setSummaryError] = useState("");

  const loadIncidents = useCallback(async (signal?: AbortSignal) => {
    setListLoading(true);
    setListError("");
    const params = new URLSearchParams();
    if (statusFilter) params.set("status", statusFilter);
    if (originFilter) params.set("origin", originFilter);
    if (branchFilter) params.set("branch", branchFilter);
    try {
      const response = await api(`/api/incidents${params.size ? `?${params.toString()}` : ""}`, { signal });
      if (!response.ok) throw new Error("No se pudo cargar el listado de incidencias.");
      setIncidents(await readResponse<Incident[]>(response));
    } catch {
      if (!signal?.aborted) {
        setIncidents([]);
        setListError("No se pudo cargar el listado de incidencias. Comprueba la conexión e inténtalo de nuevo.");
      }
    } finally {
      if (!signal?.aborted) setListLoading(false);
    }
  }, [branchFilter, originFilter, statusFilter]);

  const loadSummary = useCallback(async (signal?: AbortSignal) => {
    setSummaryLoading(true);
    setSummaryError("");
    try {
      const response = await api("/api/incidents/summary", { signal });
      if (!response.ok) throw new Error("No se pudo cargar el resumen.");
      setSummary(await readResponse<Summary>(response));
    } catch {
      if (!signal?.aborted) {
        setSummary(null);
        setSummaryError("No se pudo cargar el resumen. Puedes reintentarlo sin afectar el resto de la página.");
      }
    } finally {
      if (!signal?.aborted) setSummaryLoading(false);
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.resolve().then(() => loadIncidents(controller.signal));
    return () => controller.abort();
  }, [loadIncidents]);

  useEffect(() => {
    const controller = new AbortController();
    void Promise.resolve().then(() => loadSummary(controller.signal));
    return () => controller.abort();
  }, [loadSummary]);

  const matchingIncidents = useMemo(() => incidents, [incidents]);

  function updateDraft<K extends keyof IncidentDraft>(key: K, value: IncidentDraft[K]) {
    setDraft((current) => ({ ...current, [key]: value }));
    setFieldErrors((current) => ({ ...current, [key]: undefined }));
    setFormError("");
    setSuccess("");
  }

  async function submitIncident(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSuccess("");
    setFormError("");
    const errors: FieldErrors = {};
    if (!draft.title.trim()) errors.title = "El título es obligatorio.";
    if (!draft.description.trim()) errors.description = "La descripción es obligatoria.";
    if (!draft.category) errors.category = "Selecciona una categoría.";
    if (!draft.origin) errors.origin = "Selecciona un origen.";
    if (!draft.branch) errors.branch = "Selecciona una sede.";
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) {
      setFormError("Revisa los campos señalados antes de guardar.");
      return;
    }

    setSubmitting(true);
    try {
      const response = await api("/api/incidents", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(draft),
      });
      const payload = await readResponse<Incident | { detail?: unknown }>(response);
      if (!response.ok) {
        const validationErrors = parseFieldErrors(payload);
        setFieldErrors(validationErrors);
        throw new Error(Object.keys(validationErrors).length ? "La API indicó campos que requieren corrección." : friendlyApiMessage(payload, "No se pudo registrar la incidencia. Revisa los datos e inténtalo de nuevo."));
      }
      setDraft(EMPTY_DRAFT);
      setFieldErrors({});
      setSuccess("Incidencia registrada correctamente.");
      await Promise.all([loadIncidents(), loadSummary()]);
    } catch (cause) {
      setFormError(caughtMessage(cause, "No se pudo registrar la incidencia. Comprueba la conexión e inténtalo de nuevo."));
    } finally {
      setSubmitting(false);
    }
  }

  async function changeStatus(incident: Incident, nextStatus: IncidentStatus) {
    const previousStatus = incident.status;
    setListNotice("");
    setIncidents((current) => current.map((item) => item.id === incident.id ? { ...item, status: nextStatus } : item));
    setBusyIds((current) => [...current, incident.id]);
    try {
      const response = await api(`/api/incidents/${encodeURIComponent(incident.id)}/status`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      const payload = await readResponse<Incident | { detail?: unknown }>(response);
      if (!response.ok) throw new Error(friendlyApiMessage(payload, "No se pudo actualizar el estado. Se restauró el valor anterior."));
      const updated = payload as Incident;
      setIncidents((current) => current.map((item) => item.id === updated.id ? updated : item));
      await Promise.all([loadIncidents(), loadSummary()]);
      setListNotice("Estado de la incidencia actualizado.");
    } catch (cause) {
      setIncidents((current) => current.map((item) => item.id === incident.id ? { ...item, status: previousStatus } : item));
      setListNotice(caughtMessage(cause, "No se pudo actualizar el estado. Se restauró el valor anterior."));
    } finally {
      setBusyIds((current) => current.filter((id) => id !== incident.id));
    }
  }

  function renderFieldError(field: keyof FieldErrors) {
    return fieldErrors[field] ? <span className="field-error" id={`${field}-error`}>{fieldErrors[field]}</span> : null;
  }

  return (
    <>
      <header className="topbar"><div>HealthCore <span>/</span> Operaciones <span>/</span> Gestor de incidencias</div><span className="privacy-label">Gestión operativa</span></header>
      <div className="content incident-manager-content">
        <div className="page-heading">
          <div><p className="eyebrow">CALIDAD Y EXPERIENCIA</p><h1>Gestor de incidencias</h1><p className="description">Registra, consulta y actualiza incidencias operativas.</p></div>
          <a className="secondary-action" href="/incidents">Abrir analizador CSV</a>
        </div>

        <section className="card incident-form-card" aria-labelledby="incident-form-title">
          <div className="card-heading incident-section-heading"><div><h2 id="incident-form-title">Registrar incidencia</h2><p className="hint">Los campos marcados con * son obligatorios. El estado inicial es <code>open</code>.</p></div></div>
          <form onSubmit={submitIncident} noValidate>
            <div className="incident-form-grid">
              <label className="incident-field incident-field-wide" htmlFor="incident-title">Título *
                <input id="incident-title" value={draft.title} maxLength={120} aria-invalid={Boolean(fieldErrors.title)} aria-describedby={fieldErrors.title ? "title-error" : undefined} onChange={(event) => updateDraft("title", event.target.value)} />
                {renderFieldError("title")}
              </label>
              <label className="incident-field" htmlFor="incident-category">Categoría *
                <select id="incident-category" value={draft.category} aria-invalid={Boolean(fieldErrors.category)} aria-describedby={fieldErrors.category ? "category-error" : undefined} onChange={(event) => updateDraft("category", event.target.value)}>
                  <option value="">Selecciona una categoría</option>
                  {CATEGORIES.map((category) => <option key={category} value={category}>{categoryLabel(category)}</option>)}
                </select>
                {renderFieldError("category")}
              </label>
              <label className="incident-field" htmlFor="incident-origin">Origen *
                <select id="incident-origin" value={draft.origin} aria-invalid={Boolean(fieldErrors.origin)} aria-describedby={fieldErrors.origin ? "origin-error" : undefined} onChange={(event) => updateDraft("origin", event.target.value as IncidentOrigin)}>
                  {ORIGINS.map((origin) => <option key={origin} value={origin}>{origin}</option>)}
                </select>
                {renderFieldError("origin")}
              </label>
              <label className={`incident-field incident-branch-field ${draft.origin === "branch" ? "incident-branch-highlight" : ""}`} htmlFor="incident-branch">
                <span className="branch-label-row">Sede (branch) * {draft.origin === "branch" && <span className="branch-origin-badge">Reporte desde una sede</span>}</span>
                <select id="incident-branch" value={draft.branch} required aria-required="true" aria-invalid={Boolean(fieldErrors.branch)} aria-describedby={fieldErrors.branch ? "branch-error" : draft.origin === "branch" ? "branch-origin-hint" : undefined} onChange={(event) => updateDraft("branch", event.target.value)}>
                  <option value="">Selecciona una sede</option>
                  {BRANCHES.map((branch) => <option key={branch.value} value={branch.value}>{branch.label}</option>)}
                </select>
                {draft.origin === "branch" && <span className="branch-context-hint" id="branch-origin-hint">Confirma la sede específica desde la que se reporta la incidencia.</span>}
                {renderFieldError("branch")}
              </label>
              <label className="incident-field incident-field-wide" htmlFor="incident-description">Descripción *
                <textarea id="incident-description" rows={3} value={draft.description} aria-invalid={Boolean(fieldErrors.description)} aria-describedby={fieldErrors.description ? "description-error" : undefined} onChange={(event) => updateDraft("description", event.target.value)} />
                {renderFieldError("description")}
              </label>
            </div>
            {formError && <p className="alert incident-form-alert" role="alert">{formError}</p>}
            {success && <p className="notice" role="status">{success}</p>}
            <div className="form-actions"><button className="primary-action" type="submit" disabled={submitting}>{submitting ? <><span className="button-spinner" aria-hidden="true" /> Guardando…</> : "Registrar incidencia"}</button></div>
          </form>
        </section>

        <section className="incident-summary-section" aria-labelledby="incident-summary-title">
          <div className="section-title-row"><div><p className="eyebrow">VISIÓN GENERAL</p><h2 id="incident-summary-title">Resumen de incidencias</h2></div>{summary && <span className="summary-total">{summary.total} incidencias</span>}</div>
          {summaryLoading ? <div className="card incident-state-card" role="status"><span className="loading-spinner" /> Cargando métricas…</div> : summaryError ? (
            <div className="card incident-state-card incident-state-error" role="alert"><p>{summaryError}</p><button className="small-action" type="button" onClick={() => void loadSummary()}>Reintentar</button></div>
          ) : summary ? <div className="incident-summary-grid">
            <CountCard title="Por estado" counts={summary.by_status} label={statusLabel} />
            <CountCard title="Por categoría" counts={summary.by_category} label={categoryLabel} />
            <CountCard title="Por origen" counts={summary.by_origin} label={(key) => key} />
            <CountCard title="Por sede" counts={summary.by_branch} label={branchLabel} />
          </div> : null}
        </section>

        <section className="card incident-list-card" aria-labelledby="incident-list-title">
          <div className="incident-list-toolbar">
            <div><p className="eyebrow">SEGUIMIENTO</p><h2 id="incident-list-title">Incidencias registradas</h2><p className="hint">Los filtros se pueden combinar.</p></div>
            <div className="incident-filters">
              <label htmlFor="filter-status">Estado<select id="filter-status" value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}><option value="">Todos</option>{STATUSES.map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
              <label htmlFor="filter-origin">Origen<select id="filter-origin" value={originFilter} onChange={(event) => setOriginFilter(event.target.value)}><option value="">Todos</option>{ORIGINS.map((value) => <option key={value} value={value}>{value}</option>)}</select></label>
              <label htmlFor="filter-branch">Sede<select id="filter-branch" value={branchFilter} onChange={(event) => setBranchFilter(event.target.value)}><option value="">Todas</option>{BRANCHES.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}</select></label>
            </div>
          </div>
          {listNotice && <p className="notice incident-list-notice" role="status">{listNotice}</p>}
          {listLoading ? <div className="incident-state-card" role="status"><span className="loading-spinner" /> Cargando incidencias…</div> : listError ? (
            <div className="incident-state-card incident-state-error" role="alert"><p>{listError}</p><button className="small-action" type="button" onClick={() => void loadIncidents()}>Reintentar</button></div>
          ) : matchingIncidents.length === 0 ? (
            <div className="incident-state-card incident-empty-state"><strong>{statusFilter || originFilter || branchFilter ? "No hay incidencias para los filtros seleccionados." : "Todavía no hay incidencias registradas."}</strong><p>{statusFilter || originFilter || branchFilter ? "Prueba a cambiar o limpiar alguno de los filtros." : "Cuando registres una incidencia, aparecerá aquí."}</p></div>
          ) : (
            <div className="table-wrap">
              <table className="incident-table"><thead><tr><th>Incidencia</th><th>Categoría</th><th>Origen</th><th>Sede</th><th>Estado</th><th>Creada</th></tr></thead>
                <tbody>{matchingIncidents.map((incident) => {
                  const choices = ALLOWED_TRANSITIONS[incident.status];
                  const busy = busyIds.includes(incident.id);
                  return <tr key={incident.id}>
                    <td><strong>{incident.title}</strong><small>{incident.description}</small><code>{incident.id}</code></td>
                    <td>{categoryLabel(incident.category)}</td><td>{incident.origin}</td><td>{branchLabel(incident.branch)}</td>
                    <td><span className={`incident-status status-${incident.status}`}>{statusLabel(incident.status)}</span>{choices.length > 0 && <label className="status-update-control"><span className="sr-only">Cambiar estado de {incident.title}</span><select aria-label={`Nuevo estado para ${incident.title}`} value="" disabled={busy} onChange={(event) => { const value = event.target.value as IncidentStatus; if (value) void changeStatus(incident, value); }}><option value="">{busy ? "Actualizando…" : "Cambiar…"}</option>{choices.map((choice) => <option key={choice} value={choice}>{choice}</option>)}</select></label>}</td>
                    <td>{new Date(incident.created_at).toLocaleDateString("es", { year: "numeric", month: "short", day: "numeric" })}</td>
                  </tr>;
                })}</tbody>
              </table>
            </div>
          )}
        </section>
      </div>
    </>
  );
}
