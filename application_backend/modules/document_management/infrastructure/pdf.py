import base64
import re
from collections import defaultdict
from datetime import date
from html import escape
from io import BytesIO
from pathlib import Path

import openpyxl
import pypdfium2 as pdfium
from pypdf import PdfReader, PdfWriter
from weasyprint import HTML

from modules.client_process_data.infrastructure import object_storage
from modules.client_process_data.infrastructure.catalogs import find_catalog, find_portfolio_entities
from modules.client_process_data.infrastructure.process_data_entries import (
    compute_fire_insurance_fee,
    compute_insurance_value,
    compute_monthly_fee,
)
from modules.client_process_data.infrastructure.uploads import CONTENT_TYPE_TO_FORMAT

FORMAT_TO_CONTENT_TYPE = {value: key for key, value in CONTENT_TYPE_TO_FORMAT.items()}

LOGO_DATA_URI = "data:image/png;base64," + base64.b64encode(
    (Path(__file__).parent / "assets" / "logo.png").read_bytes()
).decode()

FILE_TYPE_LABELS = {
    1: "Negocio e Inventario", 2: "Garantía Inmueble", 3: "Garantía Vehicular", 4: "Garantía - Otras Prendas",
    5: "Consulta CR - Cédula + Autorización", 6: "Consulta CR", 7: "Certificado de Tradición y Libertad",
    8: "Información Financiera", 9: "Imágenes Información Financiera", 10: "Información Codeudores",
    11: "Seguro Contra Incendios",
}

# Catalog labels come straight from each catalog's own DB table (load_catalogs), the same source
# of truth the frontend's <SelectField> reads from -- payload values are the raw catalog ids.
# Hardcoded copies of these used to live here and silently drifted out of sync with the DB after
# migration 0021_self_guarantee_values added two new rows (kinship 14, type 2): the Acta kept
# printing the bare id for either value since neither dict knew about them.
CATALOG_NAMES = [
    "client-types", "user-document-types", "kinships", "payment-methods", "loan-destinations",
    "loan-payment-frequencies", "portfolios", "property-types", "vehicle-types",
    "personal-guarantee-kinships", "personal-guarantee-types", "ciiu-codes", "cities",
]


def load_catalogs():
    return {name: {item["id"]: item["description"] for item in find_catalog(name)} for name in CATALOG_NAMES}


def ciiu_label(code, ciiu_catalog):
    description = ciiu_catalog.get(code)
    return f"{code} - {description}" if description else code


# Mirrors web_application/document_number.js's maskDocumentNumber: NIT's canonical value already
# carries its own dash, CC/CE get thousands dots.
def format_document_number(document_type, value):
    if value in (None, "") or document_type == 0:
        return value
    return re.sub(r"\B(?=(\d{3})+(?!\d))", ".", str(value))


# Mirrors web_application/components/MatriculaInmobiliariaField.jsx's formatMatricula.
def format_matricula(value):
    digits = re.sub(r"\D", "", str(value)) if value not in (None, "") else ""
    if not digits:
        return value
    return "-".join(part for part in (digits[:3], digits[3:10]) if part)


# Mirrors web_application/components/CurrencyField.jsx: whole pesos, dot-grouped, "$" prefixed.
def money(value):
    return "$ " + f"{round(float(value)):,}".replace(",", ".")


BASE_STYLE = """
body { font-family: Helvetica, Arial, sans-serif; font-size: 10pt; color: #222; }
h2 { font-size: 13pt; font-weight: bold; text-transform: uppercase; letter-spacing: 0.5px; margin: 0 0 0.5cm; }
h3 { font-size: 11pt; font-weight: bold; margin: 0.7cm 0 0.2cm; }
table.fields { width: 100%; border-collapse: collapse; margin-bottom: 0.6cm; }
table.fields td { padding: 4px 10px; vertical-align: top; }
table.fields td.label { font-weight: bold; width: 38%; }
.card { border: 1px solid #ccc; border-radius: 4px; padding: 8px 10px; margin-bottom: 8px; }
.muted { color: #888; font-style: italic; }
.page-header { position: running(pageHeader); }
.page-header img { width: 26px; height: 26px; object-fit: contain; }
.photo-grid { display: flex; flex-wrap: wrap; gap: 10px; }
.photo-item { width: 47%; }
.photo-item img { width: 100%; max-height: 7cm; object-fit: contain; border: 1px solid #ddd; }
/* A table (see attachment_grid_html) so weasyprint can break between rows instead of moving the
   whole grid onto the next page whenever it doesn't fit where it is. */
.attachment-grid { width: 100%; border-collapse: collapse; margin: 0.1cm 0 0.6cm; }
.attachment-item { width: 50%; padding: 0 10px 10px 0; vertical-align: top; }
.attachment-item img { max-width: 8cm; max-height: 9cm; object-fit: contain; border: 1px solid #ddd; }
.cover-grid { display: flex; flex-wrap: wrap; gap: 0.5cm; margin-top: 0.5cm; }
.cover-grid-item { flex: 1 1 45%; }
.cover-grid-item img { width: 100%; max-height: 20cm; object-fit: contain; border: 1px solid #ddd; }
"""


def e(value, mapper=None):
    if value in (None, ""):
        return "<span class=\"muted\">(sin dato)</span>"
    if callable(mapper):
        return escape(str(mapper(value)))
    if mapper:
        return escape(str(mapper.get(value, value)))
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, (int, float)):
        return f"{value:,.0f}" if float(value) == int(value) else f"{value:,.2f}"
    return escape(str(value))


def fields_table(data, labels):
    """labels: [(field, display_label), (field, display_label, mapper), ...] in display order."""
    data = data or {}
    rows = []
    for item in labels:
        field, label = item[0], item[1]
        mapper = item[2] if len(item) > 2 else None
        rows.append(f"<tr><td class='label'>{escape(label)}</td><td>{e(data.get(field), mapper)}</td></tr>")
    return f"<table class='fields'>{''.join(rows)}</table>"


def cards(section_map, labels, empty_message):
    section_map = section_map or {}
    if not section_map:
        return f"<p class='muted'>{escape(empty_message)}</p>"
    return "".join(f"<div class='card'>{fields_table(card, labels)}</div>" for card in section_map.values())


def wrap_page(body_html, landscape=False, extra_css=""):
    size_rule = "letter landscape" if landscape else "letter"
    margin = "1.2cm" if landscape else "2cm"
    return f"""<html><head><meta charset="utf-8"><style>
      {BASE_STYLE}
      {extra_css}
      @page {{ size: {size_rule}; margin: {margin}; @top-right {{ content: element(pageHeader); }} }}
    </style></head><body>
      <div class="page-header"><img src="{LOGO_DATA_URI}"></div>
      {body_html}
    </body></html>"""


def render_cover_pdf(context, entity_name, entity_nit):
    today = date.today().strftime("%d/%m/%Y")
    html = f"""<html><head><meta charset="utf-8"><style>
      {BASE_STYLE}
      @page {{ size: letter; margin: 2cm; }}
      .cover {{ text-align: center; margin-top: 3cm; }}
      .cover h1 {{ font-size: 20pt; letter-spacing: 1px; margin-bottom: 0.3cm; }}
      .cover-credit {{ font-size: 12pt; letter-spacing: 0.5px; margin-bottom: 1.2cm; }}
      .cover-logo {{ width: 60px; height: 60px; object-fit: contain; margin-bottom: 1.2cm; }}
      .cover p {{ margin: 0.2cm 0; }}
      .cover-entity {{ color: #666; font-size: 9pt; margin-top: 0.6cm; }}
    </style></head><body>
      <div class="cover">
        <h1>LEVANTAMIENTO DE INFORMACIÓN</h1>
        <p class="cover-credit">CRÉDITO N. {e(context.get('credit_number'))}</p>
        <img class="cover-logo" src="{LOGO_DATA_URI}">
        <p>{escape(today)}</p>
        <p>Cliente: {e(context['client_name'])}</p>
        <p>Ejecutivo: {e(context['responsible_user_name'])}</p>
        <p class="cover-entity">{escape(entity_name)} &middot; NIT {escape(entity_nit)}</p>
      </div>
    </body></html>"""
    return HTML(string=html).write_pdf()


def render_basic_data_pdf(payload, catalogs):
    client = dict(payload.get("client") or {})
    client["client_document_number"] = format_document_number(
        client.get("user_document_type"), client.get("client_document_number")
    )
    height, weight = client.get("client_height"), client.get("client_weight")
    if height and weight:
        client["imc"] = weight / (height / 100) ** 2
    body = "<h2>Datos básicos</h2>" + fields_table(client, [
        ("client_type_id", "Tipo de cliente", catalogs["client-types"]),
        ("client_name", "Nombre"),
        ("user_document_type", "Tipo de documento", catalogs["user-document-types"]),
        ("client_document_number", "Número de documento"), ("birth_date", "Fecha de nacimiento"),
        ("birth_city_id", "Ciudad de nacimiento", catalogs["cities"]),
        ("client_ciiu_code", "Código CIIU", lambda code: ciiu_label(code, catalogs["ciiu-codes"])),
        ("client_email", "Correo"),
        ("client_contact_number", "Teléfono"), ("client_main_address", "Dirección"),
        ("main_address_city_id", "Ciudad de residencia", catalogs["cities"]),
        ("client_height", "Estatura (cm)"), ("client_weight", "Peso (kg)"),
        ("imc", "IMC", lambda v: f"{v:.1f}"),
        ("owns_real_estate", "Propiedad raíz"),
    ])
    return HTML(string=wrap_page(body)).write_pdf()


def render_qualitative_pdf(payload):
    qualitative = payload.get("qualitative_report") or {}
    rows = "".join(
        f"<p><b>{escape(label)}:</b> {e(qualitative.get(field))}</p>"
        for field, label in [
            ("main_activity", "Actividad principal"), ("products_services", "Productos y servicios"),
            ("business_organization", "Organización del negocio"), ("willingness_to_pay", "Voluntad de pago"),
            ("investment_plan", "Plan de inversión"), ("cash_flow_basis", "Base del flujo de caja"),
            ("risks", "Riesgos"), ("weaknesses", "Debilidades"), ("strengths", "Fortalezas"),
            ("final_impressions", "Impresiones finales"),
        ]
    )
    return HTML(string=wrap_page(f"<h2>Informe cualitativo</h2>{rows}")).write_pdf()


def render_photos_pdf(files, title="Fotos de la actividad"):
    if not files:
        return HTML(string=wrap_page(f"<h2>{escape(title)}</h2><p class='muted'>Sin fotos adjuntas</p>")).write_pdf()
    items = []
    for file in files:
        data = object_storage.get_object(file["storage_key"])
        mime = FORMAT_TO_CONTENT_TYPE.get(file["file_format_id"], "image/jpeg")
        b64 = base64.b64encode(data).decode()
        items.append(f"<div class='photo-item'><img src='data:{mime};base64,{b64}'></div>")
    body = f"<h2>{escape(title)}</h2><div class='photo-grid'>{''.join(items)}</div>"
    return HTML(string=wrap_page(body)).write_pdf()


def render_attachment_photos_pdf(files, title):
    """Its own page of evidentiary photos, sized as small thumbnails (attachment_grid_html's own
    CSS, the same as Garantía - Bien Inmueble's attachments) instead of render_photos_pdf's much
    larger photo-grid, which read as one or two giant images per row."""
    body = f"<h2>{escape(title)}</h2>{attachment_grid_html(files)}"
    return HTML(string=wrap_page(body)).write_pdf()


def pdf_pages_to_png(pdf_bytes, scale=2):
    """Rasterizes every page of an attached PDF (e.g. a Certificado de Tradición y Libertad) to
    PNG bytes, so it can sit inline as a small thumbnail next to a guarantee's own fields instead
    of becoming its own full-size page far away in the document."""
    document = pdfium.PdfDocument(pdf_bytes)
    pages = []
    for page in document:
        buffer = BytesIO()
        page.render(scale=scale).to_pil().save(buffer, format="PNG")
        pages.append(buffer.getvalue())
    return pages


def attachment_grid_html(files):
    """Small thumbnails for a guarantee's attached files, two per row -- photos embed as-is, a PDF
    (the Certificado de Tradición y Libertad) is rasterized first since there's no other way to
    place it inline next to the guarantee's own data.

    A table, not a flex/inline-block div: weasyprint only breaks a block box across pages by
    moving it whole onto the next one if it doesn't fit where it is, even when its content is
    inline-level and would otherwise wrap -- confirmed by rendering a 6-item div both ways with
    filler text pushed to where only two rows' worth of page space was left: the div version still
    jumped all 6 images to the next page, leaving the rest of the current one blank, while a table
    of the same items split cleanly at the row boundary, filling the remaining space."""
    if not files:
        return ""
    items = []
    for file in files:
        data = object_storage.get_object(file["storage_key"])
        if file["file_format_id"] == 0:
            pages = [(png, "image/png") for png in pdf_pages_to_png(data)]
        else:
            pages = [(data, FORMAT_TO_CONTENT_TYPE.get(file["file_format_id"], "image/jpeg"))]
        for page_bytes, mime in pages:
            b64 = base64.b64encode(page_bytes).decode()
            items.append(f"<td class='attachment-item'><img src='data:{mime};base64,{b64}'></td>")
    if len(items) % 2:
        items.append("<td class='attachment-item'></td>")
    rows = "".join(f"<tr>{items[i]}{items[i + 1]}</tr>" for i in range(0, len(items), 2))
    return f"<table class='attachment-grid'>{rows}</table>"


def render_references_pdf(payload, catalogs):
    body = "<h2>Referencias</h2>"
    body += "<h3>Referencias familiares</h3>" + cards(payload.get("family_references"), [
        ("reference_name", "Nombre"), ("kinship_id", "Parentesco", catalogs["kinships"]),
        ("reference_contact_number", "Teléfono"), ("reference_occupation", "Ocupación"),
        ("observations", "Observaciones"),
    ], "Sin referencias familiares")
    body += "<h3>Referencias del sector</h3>" + cards(payload.get("sector_references"), [
        ("name", "Nombre"), ("reference_address", "Ubicación"), ("observations", "Observaciones"),
    ], "Sin referencias del sector")
    body += "<h3>Referencias comerciales</h3>" + cards(payload.get("commercial_references"), [
        ("name", "Nombre"), ("reference_address", "Dirección"), ("reference_contact_number", "Teléfono"),
        ("reference_business_relation", "Relación comercial"), ("reference_birth_date", "Fecha de nacimiento"),
        ("payment_method_id", "Forma de pago", catalogs["payment-methods"]), ("reference_amount", "Monto", money),
        ("observations", "Observaciones"),
    ], "Sin referencias comerciales")
    return HTML(string=wrap_page(body)).write_pdf()


def render_loan_pdf(payload, catalogs):
    loan = dict(payload.get("loan") or {})
    loan["insurance_value"] = compute_insurance_value(loan)
    loan["fire_insurance_fee"] = compute_fire_insurance_fee(payload.get("property_guarantee"), loan)
    loan["monthly_fee"] = compute_monthly_fee(loan, payload.get("property_guarantee"))
    body = "<h2>Condiciones comerciales</h2>" + fields_table(loan, [
        ("loan_destination_id", "Destino", catalogs["loan-destinations"]),
        ("intended_ciiu_code", "Actividad comercial", lambda code: ciiu_label(code, catalogs["ciiu-codes"])),
        ("loan_payment_frequency_id", "Frecuencia de pago", catalogs["loan-payment-frequencies"]),
        ("portfolio_id", "Portafolio", catalogs["portfolios"]),
        ("loan_amount", "Monto", money), ("loan_term", "Plazo (meses)"), ("loan_rate", "Tasa E.A. (%)"),
        ("payday", "Día de pago"), ("insurance_value", "Valor del seguro", money),
        ("fire_insurance_fee", "Seguro contra incendios por cuota", money),
        ("monthly_fee", "Cuota mensual", money),
    ])
    return HTML(string=wrap_page(body)).write_pdf()


def render_guarantees_pdf(payload, catalogs, by_type):
    body = "<h2>Garantías</h2>"
    personal_guarantees = {}
    for key, card in (payload.get("personal_guarantees") or {}).items():
        card = dict(card)
        card["guarantee_document_number"] = format_document_number(
            card.get("user_document_type"), card.get("guarantee_document_number")
        )
        personal_guarantees[key] = card
    body += "<h3>Garantías personales</h3>" + cards(personal_guarantees, [
        ("name", "Nombre"), ("personal_guarantee_kinship_id", "Parentesco", catalogs["personal-guarantee-kinships"]),
        ("personal_guarantee_type_id", "Tipo", catalogs["personal-guarantee-types"]),
        ("user_document_type", "Tipo de documento", catalogs["user-document-types"]),
        ("guarantee_document_number", "Número de documento"),
    ], "Sin garantías personales")

    property_guarantee = payload.get("property_guarantee")
    body += "<h3>Garantía - Bien inmueble</h3>"
    if property_guarantee:
        fields = fields_table(property_guarantee, [
            ("property_type_id", "Tipo", catalogs["property-types"]),
            ("property_registration_number", "No. matrícula", format_matricula),
            ("property_commercial_value", "Valor comercial", money), ("property_cadastral_value", "Valor catastral", money),
            ("fire_insurance_value", "Valor seguro contra incendios", money),
            ("description", "Descripción"),
        ])
        photos = attachment_grid_html(by_type.get(2, []) + by_type.get(7, []) + by_type.get(11, []))
        body += f"<div class='card'>{fields}{photos}</div>"
    else:
        body += "<p class='muted'>Sin garantía inmueble</p>"

    vehicular_guarantee = payload.get("vehicular_guarantee")
    body += "<h3>Garantía - Vehículo</h3>"
    if vehicular_guarantee:
        fields = fields_table(vehicular_guarantee, [
            ("vehicle_type_id", "Tipo", catalogs["vehicle-types"]), ("license_plate", "Placa"),
            ("market_value", "Valor comercial", money), ("real_value", "Valor real", money), ("description", "Descripción"),
        ])
        photos = attachment_grid_html(by_type.get(3, []))
        body += f"<div class='card'>{fields}{photos}</div>"
    else:
        body += "<p class='muted'>Sin garantía vehicular</p>"

    extra_guarantee = payload.get("extra_guarantee")
    body += "<h3>Garantía - Otras prendas</h3>"
    if extra_guarantee:
        fields = fields_table(extra_guarantee, [
            ("identification_number", "Identificación"), ("market_value", "Valor comercial", money),
            ("real_value", "Valor real", money), ("description", "Descripción"),
        ])
        photos = attachment_grid_html(by_type.get(4, []))
        body += f"<div class='card'>{fields}{photos}</div>"
    else:
        body += "<p class='muted'>Sin otras prendas</p>"

    return HTML(string=wrap_page(body)).write_pdf()


def render_pdf_cover_grid(title, pdf_bytes):
    """A title page for the Cédula + Autorización attachment: its pages (one photo each) are
    rasterized and laid out side by side under a normal heading, instead of stamping the heading
    onto the original page -- which, since that page is a photo filling the page edge to edge,
    overlapped the photo's own content instead of sitting above it."""
    items = "".join(
        f"<div class='cover-grid-item'><img src='data:image/png;base64,{base64.b64encode(page).decode()}'></div>"
        for page in pdf_pages_to_png(pdf_bytes, scale=3)
    )
    body = f"<h2>{escape(title)}</h2><div class='cover-grid'>{items}</div>"
    return HTML(string=wrap_page(body)).write_pdf()


def overlay_title_on_first_page(title, pdf_bytes):
    """Stamps a heading onto the first page of an attached, externally-produced PDF (a scanned
    Centrales de Riesgo query) instead of inserting a separate title-only page in front of it --
    so the section's heading and its first page of content land together, and nothing here ever
    shows the attachment's original file name.

    The title page is built at the TARGET page's own size, not a fixed Letter page: a scanned or
    phone-photographed attachment is rarely Letter-sized, and merge_page composites in absolute
    coordinates, so a title positioned near the top of an assumed 792pt-tall Letter page landed
    outside a shorter page's own visible MediaBox -- rendering nothing at all (confirmed by
    rendering onto a synthetic 350x600pt page: the stamped heading never appeared)."""
    reader = PdfReader(BytesIO(pdf_bytes))
    target = reader.pages[0]
    width, height = float(target.mediabox.width), float(target.mediabox.height)
    title_html = f"""<html><head><meta charset="utf-8"><style>
      {BASE_STYLE}
      @page {{ size: {width}pt {height}pt; margin: 1cm; }}
    </style></head><body><h2>{escape(title)}</h2></body></html>"""
    title_page = PdfReader(BytesIO(HTML(string=title_html).write_pdf())).pages[0]
    writer = PdfWriter()
    # pypdf 7+ requires a page to belong to a writer before merge_page can rewrite its contents.
    first_page = writer.add_page(target)
    first_page.merge_page(title_page)
    for page in reader.pages[1:]:
        writer.add_page(page)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def format_cell(value):
    if value is None:
        return ""
    if isinstance(value, bool):
        return "Sí" if value else "No"
    if isinstance(value, (int, float)):
        return f"{value:,.0f}" if float(value) == int(value) else f"{value:,.2f}"
    return escape(str(value))


def cell_of(cell):
    """(value, inline_style) -- carries just the two bits of the original cell's look the request
    asked to keep (fill color, bold) alongside its value, so they survive trimming/transposing
    the same way the value does."""
    styles = []
    if cell.font and cell.font.bold:
        styles.append("font-weight:bold")
    fill = cell.fill
    if fill is not None and fill.fill_type == "solid" and fill.fgColor is not None and fill.fgColor.type == "rgb":
        rgb = fill.fgColor.rgb
        if rgb and rgb != "00000000":
            styles.append(f"background-color:#{rgb[-6:]}")
    return (cell.value, "; ".join(styles))


BLANK_CELL = (None, "")


def trim_empty_columns(rows):
    """Drops leading/trailing columns that are empty across every row. openpyxl's reported sheet
    dimensions reflect any cell ever touched -- a fill, a border, column formatting applied to a
    wide range -- not just cells with real values, so a sheet with content in its first 9 columns
    can still report 28. Left untrimmed, that's 19 columns of nothing sharing the page width
    equally with the ones that matter, squeezing real content unreadably narrow."""
    if not rows:
        return rows
    width = max(len(row) for row in rows)
    used = [col for col in range(width) if any(row[col][0] is not None for row in rows if col < len(row))]
    if not used:
        return rows
    first, last = used[0], used[-1]
    return [row[first:last + 1] for row in rows]


def xlsx_sheets(xlsx_bytes):
    """Every non-empty sheet in the workbook, as (sheet_name, rows) -- a financial model or
    co-debtor file commonly has more than one tab (e.g. a summary plus monthly detail), and all
    of them belong in the Acta, not just whichever one openpyxl treats as "active". Rows are kept
    as (value, style) pairs, and a blank row in the middle of a sheet is kept too (rendered as a
    thin gap rather than a normal row) -- the same section breaks the original spreadsheet used
    to separate one block from the next, instead of flattening everything into one dense table."""
    workbook = openpyxl.load_workbook(BytesIO(xlsx_bytes), data_only=True)
    sheets = []
    for sheet in workbook.worksheets:
        rows = [[cell_of(cell) for cell in row] for row in sheet.iter_rows()]
        while rows and all(value is None for value, _ in rows[0]):
            rows.pop(0)
        while rows and all(value is None for value, _ in rows[-1]):
            rows.pop()
        rows = trim_empty_columns(rows)
        if rows:
            sheets.append((sheet.title, rows))
    return sheets


def transpose(rows):
    """Swaps rows and columns, padding short rows with a blank cell first so zip doesn't drop
    cells from a longer row once a shorter one runs out."""
    width = max((len(row) for row in rows), default=0)
    padded = [tuple(row) + (BLANK_CELL,) * (width - len(row)) for row in rows]
    return list(zip(*padded))


def render_sheet_page(heading, rows):
    """Renders one sheet's rows as its own landscape page (or pages, if it's tall -- weasyprint
    paginates on its own). See render_table_page for why table-layout/wrap/transpose each exist."""
    column_count = max((len(row) for row in rows), default=0)
    if column_count > len(rows):
        rows = transpose(rows)
        column_count = max((len(row) for row in rows), default=0)
    font_size = 7.5 if column_count <= 10 else (6.5 if column_count <= 16 else 6)
    row_html = []
    for row in rows:
        if all(value is None for value, _ in row):
            row_html.append(f"<tr class='spacer'><td colspan='{column_count}'></td></tr>")
        else:
            cells = "".join(f"<td style='{style}'>{format_cell(value)}</td>" for value, style in row)
            row_html.append(f"<tr>{cells}</tr>")
    body = f"<h2>{heading}</h2><table class='financial' style='font-size: {font_size}pt;'>{''.join(row_html)}</table>"
    extra_css = (
        "table.financial { width: 100%; table-layout: fixed; border-collapse: collapse; }"
        "table.financial td { border: 1px solid #ccc; padding: 2px 4px;"
        " overflow-wrap: anywhere; word-break: break-word; }"
        "table.financial tr.spacer td { border: none; padding: 0; height: 6px; }"
    )
    return HTML(string=wrap_page(body, landscape=True, extra_css=extra_css)).write_pdf()


def render_table_page(title, xlsx_bytes):
    """Renders every non-empty sheet of an attached .xlsx (Información Financiera / Codeudores),
    each as its own standalone PDF, then stitches them together -- the same divide-and-merge
    approach as compose() uses for the Acta's top-level sections, and for the same reason: it's
    the only reliable way to know which page each sheet starts on, so the frontend's Índice can
    list every tab as its own sub-item under the section it belongs to.

    Two things used to silently lose data on a wide sheet (many period columns): the table was
    `white-space: nowrap`, so a row of columns wider than the page just ran off its right edge
    with no error and no page break -- confirmed by testing a 30-column sheet, which rendered
    only its first 18 columns, the rest clipped out of existence. `table-layout: fixed` plus
    letting cells wrap is the actual fix: the table is now forced to the page's width no matter
    how much content is in it, so nothing can fall off the edge -- long numbers wrap onto a
    second line within their cell instead.

    On top of that, a sheet with far more columns than rows (a line-item per row, a period per
    column) reads better, and needs far less wrapping, turned on its side: periods running down
    the page instead of across it, since weasyprint already paginates a tall table across pages
    on its own, the same way a normal multi-page document does.

    Returns (pdf_bytes, sheet_manifest) -- sheet_manifest is [] for a single-sheet file (nothing
    worth listing separately from the section itself), else one {"label", "start_page"} per tab.
    """
    sheets = xlsx_sheets(xlsx_bytes)
    if not sheets:
        pdf_bytes = HTML(string=wrap_page(f"<h2>{escape(title)}</h2><p class='muted'>Sin datos.</p>")).write_pdf()
        return pdf_bytes, []

    writer = PdfWriter()
    manifest = []
    page_count = 0
    for sheet_name, rows in sheets:
        heading = f"{escape(title)} &middot; {escape(sheet_name)}" if len(sheets) > 1 else escape(title)
        sheet_pdf = render_sheet_page(heading, rows)
        if len(sheets) > 1:
            manifest.append({"label": sheet_name, "start_page": page_count + 1})
        reader = PdfReader(BytesIO(sheet_pdf))
        for page in reader.pages:
            writer.add_page(page)
        page_count += len(reader.pages)

    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue(), manifest


def compose(section_specs):
    """section_specs: [(key, label_or_None, blobs), ...]. label is None for sections (the cover)
    that shouldn't appear in the frontend's Índice. Each item in blobs is either plain pdf_bytes,
    or (pdf_bytes, sub_manifest) when that blob has its own sub-sections worth surfacing (e.g. one
    entry per sheet in an attached .xlsx) -- sub_manifest's start_page is relative to that blob's
    own first page, so it's converted to an absolute page number here, same as every other page
    number in the manifest."""
    writer = PdfWriter()
    manifest = []
    page_count = 0
    for key, label, blobs in section_specs:
        entry = {"key": key, "label": label, "start_page": page_count + 1} if label else None
        children = []
        for blob in blobs:
            blob_bytes, sub_manifest = blob if isinstance(blob, tuple) else (blob, [])
            blob_start = page_count + 1
            for sub in sub_manifest:
                children.append({"label": sub["label"], "start_page": blob_start - 1 + sub["start_page"]})
            reader = PdfReader(BytesIO(blob_bytes))
            for page in reader.pages:
                writer.add_page(page)
            page_count += len(reader.pages)
        if entry:
            if children:
                entry["children"] = children
            manifest.append(entry)
    buffer = BytesIO()
    writer.write(buffer)
    return buffer.getvalue(), manifest, page_count


def render_acta_pdf(context, payload, files, on_progress=None):
    """Renders the Acta de Visita to PDF bytes, plus the section page manifest the frontend's
    Índice sidebar needs. files: find_files_for_generation(process_instance_id) rows.

    on_progress(current, total), when given, is called once per section as it finishes rendering
    (the real, slow work -- compose() below is just byte-shuffling). total is known upfront since
    every conditional section only depends on `files`, already in hand before rendering starts."""
    payload = payload or {}
    catalogs = load_catalogs()
    by_type = defaultdict(list)
    for file in files:
        by_type[file["file_type_id"]].append(file)

    portfolio_entities = find_portfolio_entities()
    portfolio_id = (payload.get("loan") or {}).get("portfolio_id")
    entity_name, entity_nit = portfolio_entities.get(portfolio_id) or portfolio_entities[0]

    def fetch(file):
        return object_storage.get_object(file["storage_key"])

    cedula_files = by_type.get(5, [])
    risk_report_files = by_type.get(6, [])
    has_risk_bureau = bool(cedula_files or risk_report_files)
    has_financial = bool(by_type.get(8))
    has_co_debtors = bool(by_type.get(10))
    total_sections = 7 + has_risk_bureau + has_financial + has_co_debtors
    completed_sections = 0

    def section_done():
        nonlocal completed_sections
        completed_sections += 1
        if on_progress:
            on_progress(completed_sections, total_sections)

    specs = []
    specs.append(("cover", None, [render_cover_pdf(context, entity_name, entity_nit)]))
    section_done()
    specs.append(("basic_data", "Datos básicos", [render_basic_data_pdf(payload, catalogs)]))
    section_done()
    specs.append(("qualitative_report", "Informe cualitativo", [render_qualitative_pdf(payload)]))
    section_done()
    specs.append(("activity_photos", "Fotos de la actividad", [render_photos_pdf(by_type.get(1, []))]))
    section_done()
    specs.append(("references", "Referencias", [render_references_pdf(payload, catalogs)]))
    section_done()
    specs.append(("loan_conditions", "Condiciones comerciales", [render_loan_pdf(payload, catalogs)]))
    section_done()
    specs.append(("guarantees", "Garantías", [render_guarantees_pdf(payload, catalogs, by_type)]))
    section_done()

    if has_risk_bureau:
        if cedula_files:
            blobs = [render_pdf_cover_grid("Centrales de Riesgo", fetch(cedula_files[0]))]
            blobs.extend(fetch(f) for f in risk_report_files)
        else:
            first, *rest = risk_report_files
            blobs = [overlay_title_on_first_page("Centrales de Riesgo", fetch(first))]
            blobs.extend(fetch(f) for f in rest)
        specs.append(("risk_bureau_queries", "Centrales de Riesgo", blobs))
        section_done()

    if has_financial:
        blobs = []
        # Fotos Información Financiera (9) accepts PDF alongside JPG/PNG (FotoRapida's acceptPdf),
        # and in practice most of these come in as PDF scans rather than photos -- attachment_grid_html
        # already rasterizes a PDF's own pages into the same small thumbnails as its image files (the
        # same helper Garantía - Bien Inmueble's own attachments use for its Certificado de Tradición),
        # so both are passed through it together instead of merging PDF pages in full-size and unindexed.
        financial_photos = by_type.get(9, [])
        if financial_photos:
            photos_title = "Fotos probatorias"
            photos_pdf = render_attachment_photos_pdf(financial_photos, photos_title)
            blobs.append((photos_pdf, [{"label": photos_title, "start_page": 1}]))
        blobs.append(render_table_page("Información Financiera", fetch(by_type[8][0])))
        specs.append(("financial_information", "Información Financiera", blobs))
        section_done()

    if has_co_debtors:
        specs.append(("co_debtors", "Codeudores", [render_table_page("Codeudores", fetch(by_type[10][0]))]))
        section_done()

    return compose(specs)