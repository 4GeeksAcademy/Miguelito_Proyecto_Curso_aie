import { notFound } from "next/navigation";
import { CandidateFormPage } from "@/components/candidates/candidate-form";
import { API_BASE_URL, getCandidateById } from "@/lib/candidate-api";
import type { EditableCandidate } from "@/types/candidate";

export default async function EditCandidatePage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  let candidate: Awaited<ReturnType<typeof getCandidateById>>;
  try {
    candidate = await getCandidateById(id);
  } catch {
    return (
      <main className="page-content">
        <div className="feedback-state feedback-error" role="alert">
          <strong>No se pudo cargar la candidatura</strong>
          <p>Comprueba tu conexión e inténtalo de nuevo.</p>
          <a href="/">Volver al listado</a>
        </div>
      </main>
    );
  }
  if (!candidate) notFound();
  return (
    <CandidateFormPage
      mode="edit"
      apiBaseUrl={API_BASE_URL}
      candidate={candidate as EditableCandidate}
    />
  );
}