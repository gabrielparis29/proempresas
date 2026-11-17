from html import escape

from weasyprint import HTML

FILE_TYPE_LABELS = {
    1: "Negocio e Inventario", 2: "Garantía Inmueble", 3: "Garantía Vehicular", 4: "Garantía - Otras Prendas",
    5: "Consulta CR - Cédula + Autorización", 6: "Consulta CR", 7: "Certificado de Tradición y Libertad",
    8: "Información Financiera", 9: "Imágenes Información Financiera", 10: "Información Codeudores",
}

STYLE = """
@page { size: letter; margin: 2cm; }
body { font-family: sans-serif; font-size: 10pt; color: #222; }
h1 { font-size: 16pt; margin-bottom: 0; }
h2 { font-size: 12pt; border-bottom: 1px solid #999; margin-top: 1.2em; }
table { width: 100%; border-collapse: collapse; margin-bottom: 0.5em; }
td { padding: 2px 6px; vertical-align: top; }
td.label { color: #555; width: 35%; }
.card { border: 1px solid #ccc; padding: 6px; margin-bottom: 4px; }
.muted { color: #888; font-style: italic; }
"""


def e(value):
    if value in (None, ""):
        return "<span class=\"muted\">(sin dato)</span>"
    if isinstance(value, bool):
        return "Sí" if value else "No"
    return escape(str(value))


def fields_table(data, labels):
    """labels: [(field, display_label), ...] in display order."""
    data = data or {}
    rows = "".join(f"<tr><td class='label'>{escape(label)}</td><td>{e(data.get(field))}</td></tr>" for field, label in labels)
    return f"<table>{rows}</table>"


def cards(section_map, labels, empty_message):
    section_map = section_map or {}
    if not section_map:
        return f"<p class='muted'>{escape(empty_message)}</p>"
    return "".join(f"<div class='card'>{fields_table(card, labels)}</div>" for card in section_map.values())


def render_acta_pdf(context, payload, file_counts):
    """Renders the Acta de Visita (draft, pre-consolidation) to PDF bytes."""
    payload = payload or {}
    client = payload.get("client") or {}
    loan = payload.get("loan") or {}
    qualitative = payload.get("qualitative_report") or {}

    files_html = "".join(
        f"<tr><td class='label'>{escape(FILE_TYPE_LABELS.get(type_id, f'Tipo {type_id}'))}</td><td>{count}</td></tr>"
        for type_id, count in sorted(file_counts.items())
    ) or "<tr><td class='muted'>Sin archivos adjuntos</td></tr>"

    qualitative_html = "".join(
        f"<p><b>{escape(label)}:</b> {e(qualitative.get(field))}</p>"
        for field, label in [
            ("main_activity", "Actividad principal"), ("products_services", "Productos y servicios"),
            ("business_organization", "Organización del negocio"), ("willingness_to_pay", "Voluntad de pago"),
            ("investment_plan", "Plan de inversión"), ("cash_flow_basis", "Base del flujo de caja"),
            ("risks", "Riesgos"), ("weaknesses", "Debilidades"), ("strengths", "Fortalezas"),
            ("final_impressions", "Impresiones finales"),
        ]
    )

    html = f"""
    <html><head><meta charset="utf-8"><style>{STYLE}</style></head><body>
      <h1>Acta de Visita</h1>
      <table>
        <tr><td class="label">Proceso</td><td>{e(context['process_name'])}</td></tr>
        <tr><td class="label">Cliente</td><td>{e(context['client_name'])}</td></tr>
        <tr><td class="label">Responsable</td><td>{e(context['responsible_user_name'])}</td></tr>
        <tr><td class="label">Fecha de inicio</td><td>{e(context['started_at'])}</td></tr>
      </table>

      <h2>Datos básicos</h2>
      {fields_table(client, [
          ("client_name", "Nombre"), ("user_document_type", "Tipo de documento"),
          ("client_document_number", "Número de documento"), ("birth_date", "Fecha de nacimiento"),
          ("client_ciiu_code", "Código CIIU"), ("client_email", "Correo"),
          ("client_contact_number", "Teléfono"), ("client_main_address", "Dirección"),
          ("client_height", "Estatura (cm)"), ("client_weight", "Peso (kg)"),
          ("owns_real_estate", "Propiedad raíz"),
      ])}

      <h2>Informe cualitativo</h2>
      {qualitative_html}

      <h2>Referencias familiares</h2>
      {cards(payload.get("family_references"), [
          ("reference_name", "Nombre"), ("kinship_id", "Parentesco"),
          ("reference_contact_number", "Teléfono"), ("reference_occupation", "Ocupación"),
          ("observations", "Observaciones"),
      ], "Sin referencias familiares")}

      <h2>Referencias del sector</h2>
      {cards(payload.get("sector_references"), [
          ("name", "Nombre"), ("reference_address", "Ubicación"), ("observations", "Observaciones"),
      ], "Sin referencias del sector")}

      <h2>Referencias comerciales</h2>
      {cards(payload.get("commercial_references"), [
          ("name", "Nombre"), ("reference_address", "Dirección"), ("reference_contact_number", "Teléfono"),
          ("reference_business_relation", "Relación comercial"), ("payment_method_id", "Forma de pago"),
          ("reference_amount", "Monto"), ("observations", "Observaciones"),
      ], "Sin referencias comerciales")}

      <h2>Condiciones comerciales</h2>
      {fields_table(loan, [
          ("loan_destination_id", "Destino"), ("intended_ciiu_code", "Actividad comercial"),
          ("loan_payment_frequency_id", "Frecuencia de pago"), ("portfolio_id", "Portafolio"),
          ("loan_amount", "Monto"), ("loan_term", "Plazo (meses)"), ("loan_rate", "Tasa E.A. (%)"),
          ("payday", "Día de pago"),
      ])}

      <h2>Garantías personales</h2>
      {cards(payload.get("personal_guarantees"), [
          ("name", "Nombre"), ("personal_guarantee_kinship_id", "Parentesco"),
          ("personal_guarantee_type_id", "Tipo"), ("user_document_type", "Tipo de documento"),
          ("guarantee_document_number", "Número de documento"),
      ], "Sin garantías personales")}

      <h2>Garantía - Bien inmueble</h2>
      {fields_table(payload.get("property_guarantee"), [
          ("property_type_id", "Tipo"), ("property_registration_number", "No. matrícula"),
          ("property_commercial_value", "Valor comercial"), ("property_cadastral_value", "Valor catastral"),
          ("description", "Descripción"),
      ]) if payload.get("property_guarantee") else "<p class='muted'>Sin garantía inmueble</p>"}

      <h2>Garantía - Vehículo</h2>
      {fields_table(payload.get("vehicular_guarantee"), [
          ("vehicle_type_id", "Tipo"), ("license_plate", "Placa"), ("market_value", "Valor comercial"),
          ("real_value", "Valor real"), ("description", "Descripción"),
      ]) if payload.get("vehicular_guarantee") else "<p class='muted'>Sin garantía vehicular</p>"}

      <h2>Garantía - Otras prendas</h2>
      {fields_table(payload.get("extra_guarantee"), [
          ("identification_number", "Identificación"), ("market_value", "Valor comercial"),
          ("real_value", "Valor real"), ("description", "Descripción"),
      ]) if payload.get("extra_guarantee") else "<p class='muted'>Sin otras prendas</p>"}

      <h2>Archivos adjuntos</h2>
      <table>{files_html}</table>
    </body></html>
    """
    return HTML(string=html).write_pdf()