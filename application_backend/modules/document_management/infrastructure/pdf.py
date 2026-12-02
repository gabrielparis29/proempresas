import base64
from collections import defaultdict
from datetime import date
from html import escape
from io import BytesIO
from pathlib import Path

import openpyxl
from pypdf import PdfReader, PdfWriter
from weasyprint import HTML

from modules.client_process_data.infrastructure import object_storage
from modules.client_process_data.infrastructure.uploads import CONTENT_TYPE_TO_FORMAT

FORMAT_TO_CONTENT_TYPE = {value: key for key, value in CONTENT_TYPE_TO_FORMAT.items()}

LOGO_DATA_URI = "data:image/png;base64," + base64.b64encode(
    (Path(__file__).parent / "assets" / "logo.png").read_bytes()
).decode()

FILE_TYPE_LABELS = {
    1: "Negocio e Inventario", 2: "Garantía Inmueble", 3: "Garantía Vehicular", 4: "Garantía - Otras Prendas",
    5: "Consulta CR - Cédula + Autorización", 6: "Consulta CR", 7: "Certificado de Tradición y Libertad",
    8: "Información Financiera", 9: "Imágenes Información Financiera", 10: "Información Codeudores",
}

# Catalog labels (relational_database/modules/.../0002-0005_*.py). Payload values are the raw
# catalog ids, same as what the frontend's <SelectField> sends -- the Acta shows people the
# label, never the id.
CLIENT_TYPE_LABELS = {0: "Natural", 1: "Jurídico"}
USER_DOCUMENT_TYPE_LABELS = {0: "NIT", 1: "C.C", 2: "C.E"}
KINSHIP_LABELS = {
    0: "Hijo / Hija", 1: "Padre / Madre", 2: "Nieto / Nieta", 3: "Abuelo / Abuela", 4: "Hermano / Hermana",
    5: "Tío / Tía", 6: "Sobrino / Sobrina", 7: "Primo / Prima", 8: "Cónyuge", 9: "Suegro / Suegra",
    10: "Cuñado / Cuñada", 11: "Otro",
}
PAYMENT_METHOD_LABELS = {0: "Contado", 1: "A crédito"}
LOAN_DESTINATION_LABELS = {0: "Capital de Trabajo", 1: "Compra de Cartera", 2: "Activo Fijo"}
LOAN_PAYMENT_FREQUENCY_LABELS = {0: "Semanal", 1: "Mensual", 2: "Anual"}
PORTFOLIO_LABELS = {0: "Promociones", 1: "Finnet", 2: "Finance", 3: "Oscorp"}
PROPERTY_TYPE_LABELS = {
    0: "Apartamento", 1: "Casa", 2: "Local comercial", 3: "Oficina", 4: "Bodega", 5: "Finca",
    6: "Terreno urbano", 7: "Lote rural", 8: "Depósito", 9: "Copropiedad sobre inmueble",
}
VEHICLE_TYPE_LABELS = {
    0: "Otro", 1: "Automóvil particular", 2: "Camioneta SUV", 3: "Camioneta Pickup", 4: "Furgón / Van",
    5: "Taxi", 6: "Motocicleta", 7: "Motocarro", 8: "Camión ligero", 9: "Camión pesado", 10: "Tractocamión",
    11: "Bus", 12: "Microbús / Buseta", 13: "Maquinaria amarilla", 14: "Tractor agrícola",
    15: "Remolque / Semirremolque",
}
PERSONAL_GUARANTEE_KINSHIP_LABELS = {
    0: "Conocido", 1: "Socio / Coasociado", 2: "Hijo / Hija", 3: "Padre / Madre", 4: "Nieto / Nieta",
    5: "Abuelo / Abuela", 6: "Hermano / Hermana", 7: "Tío / Tía", 8: "Sobrino / Sobrina", 9: "Primo / Prima",
    10: "Cónyuge", 11: "Suegro / Suegra", 12: "Cuñado / Cuñada", 13: "Otro",
}
PERSONAL_GUARANTEE_TYPE_LABELS = {0: "Suficiente", 1: "Insuficiente"}

# shortcut: fictional placeholder NITs, one per portfolio, until the real entity data is defined.
PORTFOLIO_ENTITIES = {
    0: ("Promociones Empresariales S.A.S", "900.591.007-0"),
    1: ("Finnet S.A.S", "901.234.561-7"),
    2: ("Finance S.A.S", "901.345.672-4"),
    3: ("Oscorp S.A.S", "901.456.783-9"),
}
DEFAULT_ENTITY = PORTFOLIO_ENTITIES[0]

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
.photo-caption { font-size: 8pt; color: #666; margin: 2px 0 0; }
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
      .cover h1 {{ font-size: 20pt; letter-spacing: 1px; margin-bottom: 1.5cm; }}
      .cover-logo {{ width: 110px; height: 110px; object-fit: contain; margin-bottom: 1.2cm; }}
      .cover p {{ margin: 0.2cm 0; }}
      .cover-entity {{ color: #666; font-size: 9pt; margin-top: 0.6cm; }}
    </style></head><body>
      <div class="cover">
        <h1>ACTA DE VISITA</h1>
        <img class="cover-logo" src="{LOGO_DATA_URI}">
        <p><b>{e(context['process_name'])}</b></p>
        <p>{escape(today)}</p>
        <p>{e(context['client_name'])}</p>
        <p>{e(context['responsible_user_name'])}</p>
        <p class="cover-entity">{escape(entity_name)} &middot; NIT {escape(entity_nit)}</p>
      </div>
    </body></html>"""
    return HTML(string=html).write_pdf()


def render_basic_data_pdf(payload):
    body = "<h2>Datos básicos</h2>" + fields_table(payload.get("client"), [
        ("client_type_id", "Tipo de cliente", CLIENT_TYPE_LABELS),
        ("client_name", "Nombre"),
        ("user_document_type", "Tipo de documento", USER_DOCUMENT_TYPE_LABELS),
        ("client_document_number", "Número de documento"), ("birth_date", "Fecha de nacimiento"),
        ("client_ciiu_code", "Código CIIU"), ("client_email", "Correo"),
        ("client_contact_number", "Teléfono"), ("client_main_address", "Dirección"),
        ("client_height", "Estatura (cm)"), ("client_weight", "Peso (kg)"),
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
        items.append(
            f"<div class='photo-item'><img src='data:{mime};base64,{b64}'>"
            f"<p class='photo-caption'>{escape(file['original_name'])}</p></div>"
        )
    body = f"<h2>{escape(title)}</h2><div class='photo-grid'>{''.join(items)}</div>"
    return HTML(string=wrap_page(body)).write_pdf()


def render_references_pdf(payload):
    body = "<h2>Referencias</h2>"
    body += "<h3>Referencias familiares</h3>" + cards(payload.get("family_references"), [
        ("reference_name", "Nombre"), ("kinship_id", "Parentesco", KINSHIP_LABELS),
        ("reference_contact_number", "Teléfono"), ("reference_occupation", "Ocupación"),
        ("observations", "Observaciones"),
    ], "Sin referencias familiares")
    body += "<h3>Referencias del sector</h3>" + cards(payload.get("sector_references"), [
        ("name", "Nombre"), ("reference_address", "Ubicación"), ("observations", "Observaciones"),
    ], "Sin referencias del sector")
    body += "<h3>Referencias comerciales</h3>" + cards(payload.get("commercial_references"), [
        ("name", "Nombre"), ("reference_address", "Dirección"), ("reference_contact_number", "Teléfono"),
        ("reference_business_relation", "Relación comercial"), ("reference_birth_date", "Fecha de nacimiento"),
        ("payment_method_id", "Forma de pago", PAYMENT_METHOD_LABELS), ("reference_amount", "Monto"),
        ("observations", "Observaciones"),
    ], "Sin referencias comerciales")
    return HTML(string=wrap_page(body)).write_pdf()


def render_loan_pdf(payload):
    body = "<h2>Condiciones comerciales</h2>" + fields_table(payload.get("loan"), [
        ("loan_destination_id", "Destino", LOAN_DESTINATION_LABELS), ("intended_ciiu_code", "Actividad comercial"),
        ("loan_payment_frequency_id", "Frecuencia de pago", LOAN_PAYMENT_FREQUENCY_LABELS),
        ("portfolio_id", "Portafolio", PORTFOLIO_LABELS),
        ("loan_amount", "Monto"), ("loan_term", "Plazo (meses)"), ("loan_rate", "Tasa E.A. (%)"),
        ("payday", "Día de pago"), ("insurance_value", "Valor del seguro"),
    ])
    return HTML(string=wrap_page(body)).write_pdf()


def render_guarantees_pdf(payload):
    body = "<h2>Garantías</h2>"
    body += "<h3>Garantías personales</h3>" + cards(payload.get("personal_guarantees"), [
        ("name", "Nombre"), ("personal_guarantee_kinship_id", "Parentesco", PERSONAL_GUARANTEE_KINSHIP_LABELS),
        ("personal_guarantee_type_id", "Tipo", PERSONAL_GUARANTEE_TYPE_LABELS),
        ("user_document_type", "Tipo de documento", USER_DOCUMENT_TYPE_LABELS),
        ("guarantee_document_number", "Número de documento"),
    ], "Sin garantías personales")

    property_guarantee = payload.get("property_guarantee")
    body += "<h3>Garantía - Bien inmueble</h3>" + (fields_table(property_guarantee, [
        ("property_type_id", "Tipo", PROPERTY_TYPE_LABELS), ("property_registration_number", "No. matrícula"),
        ("property_commercial_value", "Valor comercial"), ("property_cadastral_value", "Valor catastral"),
        ("description", "Descripción"),
    ]) if property_guarantee else "<p class='muted'>Sin garantía inmueble</p>")

    vehicular_guarantee = payload.get("vehicular_guarantee")
    body += "<h3>Garantía - Vehículo</h3>" + (fields_table(vehicular_guarantee, [
        ("vehicle_type_id", "Tipo", VEHICLE_TYPE_LABELS), ("license_plate", "Placa"),
        ("market_value", "Valor comercial"), ("real_value", "Valor real"), ("description", "Descripción"),
    ]) if vehicular_guarantee else "<p class='muted'>Sin garantía vehicular</p>")

    extra_guarantee = payload.get("extra_guarantee")
    body += "<h3>Garantía - Otras prendas</h3>" + (fields_table(extra_guarantee, [
        ("identification_number", "Identificación"), ("market_value", "Valor comercial"),
        ("real_value", "Valor real"), ("description", "Descripción"),
    ]) if extra_guarantee else "<p class='muted'>Sin otras prendas</p>")

    return HTML(string=wrap_page(body)).write_pdf()


def render_divider_pdf(title, files):
    names = ", ".join(escape(file["original_name"]) for file in files)
    body = f"<h2>{escape(title)}</h2><p>Se incluyen a continuación: {names}.</p>"
    return HTML(string=wrap_page(body)).write_pdf()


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


def render_acta_pdf(context, payload, files):
    """Renders the Acta de Visita to PDF bytes, plus the section page manifest the frontend's
    Índice sidebar needs. files: find_files_for_generation(process_instance_id) rows."""
    payload = payload or {}
    by_type = defaultdict(list)
    for file in files:
        by_type[file["file_type_id"]].append(file)

    portfolio_id = (payload.get("loan") or {}).get("portfolio_id")
    entity_name, entity_nit = PORTFOLIO_ENTITIES.get(portfolio_id, DEFAULT_ENTITY)

    def fetch(file):
        return object_storage.get_object(file["storage_key"])

    specs = [
        ("cover", None, [render_cover_pdf(context, entity_name, entity_nit)]),
        ("basic_data", "Datos básicos", [render_basic_data_pdf(payload)]),
        ("qualitative_report", "Informe cualitativo", [render_qualitative_pdf(payload)]),
        ("activity_photos", "Fotos de la actividad", [render_photos_pdf(by_type.get(1, []))]),
        ("references", "Referencias", [render_references_pdf(payload)]),
        ("loan_conditions", "Condiciones comerciales", [render_loan_pdf(payload)]),
        ("guarantees", "Garantías", [render_guarantees_pdf(payload)]),
    ]

    risk_files = by_type.get(5, []) + by_type.get(6, [])
    if risk_files:
        specs.append(("risk_bureau_queries", "Centrales de Riesgo",
                      [render_divider_pdf("Centrales de Riesgo", risk_files)] + [fetch(f) for f in risk_files]))

    if by_type.get(7):
        specs.append(("ctl", "Certificado de Tradición y Libertad",
                      [render_divider_pdf("Certificado de Tradición y Libertad", by_type[7])]
                      + [fetch(f) for f in by_type[7]]))

    if by_type.get(8):
        blobs = [render_table_page("Información Financiera", fetch(by_type[8][0]))]
        if by_type.get(9):
            blobs.append(render_photos_pdf(by_type[9], title="Fotos Información Financiera"))
        specs.append(("financial_information", "Información Financiera", blobs))

    if by_type.get(10):
        specs.append(("co_debtors", "Codeudores", [render_table_page("Codeudores", fetch(by_type[10][0]))]))

    return compose(specs)