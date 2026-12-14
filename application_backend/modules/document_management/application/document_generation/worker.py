from modules.client_process_data.infrastructure import object_storage
from modules.client_process_data.infrastructure.process_data_entries import external_loan_number, find_entry
from modules.client_process_data.infrastructure.uploads import find_files_for_generation
from modules.document_management.infrastructure.documents import (
    find_generation_context,
    mark_failed,
    mark_generated,
    update_document_progress,
)
from modules.document_management.infrastructure.pdf import render_acta_pdf
from modules.process_management.infrastructure.process_definitions import find_process_steps


def generate_document_pdf(job):
    """Renders the Acta de Visita from the current draft and uploads it.

    Any failure here (a render bug, S3 unreachable) marks the document FAILED and returns
    normally: the job itself is done either way, since Modificar then Generar is the designed
    retry path (a fresh document, not a job-level retry of the same render).
    """
    document_id = job["document_id"]
    context = find_generation_context(document_id)
    if context is None:
        return

    try:
        subprocess_id = find_process_steps(context["process_id"])[context["current_step"]]["subprocess_id"]
        entry = find_entry(context["process_data_id"], subprocess_id)
        payload = entry["payload"] if entry else {}
        files = find_files_for_generation(context["process_instance_id"])
        context = dict(context)
        context["credit_number"] = external_loan_number(
            (payload.get("loan") or {}).get("portfolio_id"), context["responsible_user_id"], context["consecutive_number"]
        )
        pdf_bytes, section_pages, page_count = render_acta_pdf(
            context, payload, files,
            on_progress=lambda current, total: update_document_progress(document_id, current, total),
        )

        storage_key = f"documents/{document_id}.pdf"
        object_storage.put_object(storage_key, pdf_bytes, "application/pdf")
        mark_generated(document_id, storage_key, section_pages, page_count)
    except Exception:
        mark_failed(document_id)