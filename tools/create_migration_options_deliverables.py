from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(r"E:\codex\work\migration")
OUT_DIR = ROOT / "docs" / "migration"
DOCX_OUT = OUT_DIR / "MigrationOptionsOrganized.docx"
HTML_OUT = OUT_DIR / "migration-options-runbook.html"
OPTIONS_HTML_OUT = OUT_DIR / "migration-options-organized.html"
ASSET_DIR = OUT_DIR / "assets"
GATEWAY_DIAGRAM = ASSET_DIR / "gateway-read-routing.png"
FACADE_SEQUENCE_DIAGRAM = ASSET_DIR / "compatibility-facade-sequence.png"
OPTIONS_DIAGRAM = ASSET_DIR / "migration-options-overview.png"
BIG_BANG_DIAGRAM = ASSET_DIR / "big-bang-conversion-flow.png"
DUAL_READ_DIAGRAM = ASSET_DIR / "dual-read-migration-flow.png"
SHADOW_STORE_DIAGRAM = ASSET_DIR / "shadow-store-migration-flow.png"


def shade(cell, fill):
    props = cell._tc.get_or_add_tcPr()
    shading = OxmlElement("w:shd")
    shading.set(qn("w:fill"), fill)
    props.append(shading)


def set_cell_margins(cell, top=100, start=120, bottom=100, end=120):
    tc = cell._tc
    tc_pr = tc.get_or_add_tcPr()
    tc_mar = tc_pr.first_child_found_in("w:tcMar")
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        tc_pr.append(tc_mar)
    for side, value in (("top", top), ("start", start), ("bottom", bottom), ("end", end)):
        node = tc_mar.find(qn(f"w:{side}"))
        if node is None:
            node = OxmlElement(f"w:{side}")
            tc_mar.append(node)
        node.set(qn("w:w"), str(value))
        node.set(qn("w:type"), "dxa")


def set_repeat_table_header(row):
    tr_pr = row._tr.get_or_add_trPr()
    header = OxmlElement("w:tblHeader")
    header.set(qn("w:val"), "true")
    tr_pr.append(header)


def add_text(paragraph, text, bold=False, italic=False, color=None, size=None):
    run = paragraph.add_run(text)
    run.bold = bold
    run.italic = italic
    if color:
        run.font.color.rgb = RGBColor(*color)
    if size:
        run.font.size = Pt(size)
    run.font.name = "Aptos"
    run._element.rPr.rFonts.set(qn("w:ascii"), "Aptos")
    run._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos")
    return run


def add_bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.paragraph_format.space_after = Pt(3)
    add_text(p, text)


def add_number(doc, text):
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.space_after = Pt(4)
    add_text(p, text)


def add_table(doc, headers, rows, widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.style = "Table Grid"
    table.autofit = False
    header = table.rows[0]
    set_repeat_table_header(header)
    for i, text in enumerate(headers):
        cell = header.cells[i]
        shade(cell, "17365D")
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_margins(cell)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        add_text(p, text, bold=True, color=(255, 255, 255), size=8.5)
        if widths:
            cell.width = Inches(widths[i])
    for row_values in rows:
        row = table.add_row()
        for i, text in enumerate(row_values):
            cell = row.cells[i]
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            if widths:
                cell.width = Inches(widths[i])
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            add_text(p, text, size=8.5)
    doc.add_paragraph().paragraph_format.space_after = Pt(3)
    return table


def heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.paragraph_format.space_before = Pt(12 if level == 1 else 8)
    p.paragraph_format.space_after = Pt(5)
    add_text(p, text, bold=True, size=15 if level == 1 else 12)
    return p


def body(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.12
    add_text(p, text, size=10.5)
    return p


def diagram_font(size, bold=False):
    candidates = [
        r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default()


def centered_text(draw, box, text, font, fill):
    x1, y1, x2, y2 = box
    bbox = draw.multiline_textbbox((0, 0), text, font=font, spacing=5, align="center")
    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    draw.multiline_text(((x1 + x2 - width) / 2, (y1 + y2 - height) / 2), text, font=font, fill=fill, spacing=5, align="center")


def rounded_box(draw, box, fill, outline, text, font, text_fill=(255, 255, 255)):
    draw.rounded_rectangle(box, radius=18, fill=fill, outline=outline, width=3)
    centered_text(draw, box, text, font, text_fill)


def arrow(draw, start, end, fill=(44, 83, 126), width=6):
    draw.line([start, end], fill=fill, width=width)
    x1, y1 = start
    x2, y2 = end
    if abs(x2 - x1) >= abs(y2 - y1):
        direction = 1 if x2 > x1 else -1
        points = [(x2, y2), (x2 - 18 * direction, y2 - 10), (x2 - 18 * direction, y2 + 10)]
    else:
        direction = 1 if y2 > y1 else -1
        points = [(x2, y2), (x2 - 10, y2 - 18 * direction), (x2 + 10, y2 - 18 * direction)]
    draw.polygon(points, fill=fill)


def ensure_gateway_diagram():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1600, 820), "white")
    draw = ImageDraw.Draw(image)
    title_font = diagram_font(34, bold=True)
    label_font = diagram_font(23, bold=True)
    text_font = diagram_font(21)
    small_font = diagram_font(18)
    navy = (23, 54, 93)
    blue = (27, 106, 170)
    teal = (14, 116, 144)
    gray = (74, 85, 104)
    light = (234, 244, 251)
    legacy = (148, 61, 24)
    target = (22, 101, 52)

    draw.text((60, 34), "Gateway read and reveal routing", font=title_font, fill=navy)
    draw.text((60, 84), "Preferred decision input: persisted token provider or version metadata", font=small_font, fill=gray)

    rounded_box(draw, (80, 180, 410, 305), blue, navy, "Application\nlegacy API request", label_font)
    rounded_box(draw, (610, 165, 990, 320), navy, navy, "API gateway or\ntranslation service", label_font)
    rounded_box(draw, (580, 390, 1020, 530), teal, navy, "Read routing decision\nprovider/version metadata preferred", label_font)
    rounded_box(draw, (140, 590, 530, 700), legacy, navy, "Legacy Voltage reveal path\nlegacy response mapping", text_font)
    rounded_box(draw, (1060, 590, 1460, 700), target, navy, "Thales reveal path\nrequest and response mapping", text_font)

    arrow(draw, (410, 242), (610, 242))
    arrow(draw, (800, 320), (800, 390))
    arrow(draw, (680, 530), (350, 590))
    arrow(draw, (920, 530), (1260, 590))

    draw.text((194, 545), "legacy provider", font=small_font, fill=legacy)
    draw.text((1080, 545), "target provider", font=small_font, fill=target)
    draw.text((62, 345), "The routing layer is an intelligent router for reads and reveals, not a blind translator.", font=small_font, fill=gray)
    draw.text((62, 755), "Write and protect routing is a separate decision: move new writes only after provider/version persistence or synchronized cutover is ready.", font=small_font, fill=gray)
    image.save(GATEWAY_DIAGRAM)


def ensure_facade_sequence_diagram():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1800, 720), "white")
    draw = ImageDraw.Draw(image)
    title_font = diagram_font(34, bold=True)
    label_font = diagram_font(18, bold=True)
    detail_font = diagram_font(15)
    small_font = diagram_font(18)
    navy = (23, 54, 93)
    gray = (74, 85, 104)
    colors = [(33, 101, 163), (18, 119, 139), (52, 122, 78), (185, 104, 26), (116, 74, 148)]
    phases = [
        ("1. Validate", "Replicate policies\nand prove behavior"),
        ("2. Passthrough", "Deploy the routing layer\nwithout changing calls"),
        ("3. Convert", "Batch historical values\nand manage deltas"),
        ("4. Translate", "Route reads by version\nand control new writes"),
        ("5. Modernize", "Move callers to Thales\nand retire legacy access"),
    ]
    draw.text((60, 32), "Recommended gateway or translation-service sequence", font=title_font, fill=navy)
    draw.text((60, 82), "A controlled sequence for high-availability programs with a shared legacy API contract", font=small_font, fill=gray)
    width, height, top = 285, 205, 180
    start_x, gap = 55, 70
    for index, ((phase, detail), color) in enumerate(zip(phases, colors)):
        x1 = start_x + index * (width + gap)
        x2 = x1 + width
        rounded_box(draw, (x1, top, x2, top + height), color, navy, f"{phase}\n\n{detail}", label_font)
        if index < len(phases) - 1:
            arrow(draw, (x2, top + height / 2), (x2 + gap, top + height / 2))
    draw.rounded_rectangle((70, 505, 1730, 640), radius=18, fill=(234, 244, 251), outline=(184, 204, 221), width=2)
    centered_text(draw, (100, 520, 1700, 625), "Critical control: retain the legacy reveal path until provider/version routing, batch reconciliation, exception handling, and the approved rollback window confirm that legacy-protected values are no longer required.", detail_font, gray)
    image.save(FACADE_SEQUENCE_DIAGRAM)


def ensure_options_diagram():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1600, 1250), "white")
    draw = ImageDraw.Draw(image)
    title_font = diagram_font(34, bold=True)
    label_font = diagram_font(17, bold=True)
    detail_font = diagram_font(16)
    navy = (23, 54, 93)
    gray = (74, 85, 104)
    fills = [(238, 246, 252), (250, 241, 232), (235, 248, 240), (238, 242, 255), (248, 239, 252)]
    accents = [(33, 101, 163), (170, 83, 25), (37, 125, 76), (65, 89, 170), (126, 78, 147)]
    options = [
        ("1. Compatibility assessment", "Use when: interoperability might be proven.", "Trade-off: validates facts but does not convert incompatible stored values."),
        ("2. Big bang conversion", "Use when: outage is acceptable and volume is bounded.", "Trade-off: clean single-provider end state, but highest cutover and rollback exposure."),
        ("3. Dual read with discriminator", "Use when: high availability and explicit provider/version routing are available.", "Trade-off: low outage risk, but temporary dual operation and reconciliation are required."),
        ("4. Gateway facade plus dual read", "Use when: many callers share a legacy API contract.", "Trade-off: reduces caller changes, but the gateway becomes a production dependency."),
        ("5. Shadow column or parallel store", "Use when: schema change is feasible and query behavior needs validation.", "Trade-off: strongest comparison and rollback posture, but more database and application work."),
    ]
    draw.text((60, 32), "Migration options at a glance", font=title_font, fill=navy)
    draw.text((60, 82), "Select the pattern by availability needs, data-state control, schema flexibility, and rollback tolerance", font=detail_font, fill=gray)
    y = 145
    for index, ((title, use_when, tradeoff), fill, accent) in enumerate(zip(options, fills, accents)):
        box = (65, y, 1535, y + 180)
        draw.rounded_rectangle(box, radius=18, fill=fill, outline=accent, width=3)
        draw.rounded_rectangle((65, y, 455, y + 180), radius=18, fill=accent, outline=accent, width=3)
        centered_text(draw, (85, y + 22, 435, y + 158), title, label_font, (255, 255, 255))
        draw.text((495, y + 38), use_when, font=label_font, fill=navy)
        draw.multiline_text((495, y + 88), tradeoff, font=detail_font, fill=gray, spacing=5)
        y += 205
    image.save(OPTIONS_DIAGRAM)


def ensure_big_bang_diagram():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1600, 900), "white")
    draw = ImageDraw.Draw(image)
    title = diagram_font(34, bold=True)
    label = diagram_font(22, bold=True)
    small = diagram_font(18)
    navy, gray, orange, green, blue = (23, 54, 93), (74, 85, 104), (175, 78, 22), (22, 101, 52), (27, 106, 170)
    draw.text((60, 34), "Big bang conversion with a retained Voltage rollback copy", font=title, fill=navy)
    draw.text((60, 85), "A second table or database copy can make rollback simple during the write-freeze window.", font=small, fill=gray)
    rounded_box(draw, (60, 170, 330, 310), orange, navy, "1. Pause writes\nfor the cutover window", label)
    rounded_box(draw, (385, 170, 655, 310), blue, navy, "2. Retain original\nVoltage table or copy\nunchanged", label)
    rounded_box(draw, (710, 170, 980, 310), green, navy, "3. Convert into a\nseparate Thales table\nor database copy", label)
    rounded_box(draw, (1035, 170, 1305, 310), blue, navy, "4. Reconcile and\nvalidate Thales data", label)
    rounded_box(draw, (1360, 170, 1580, 310), navy, navy, "5. Switch gateway\nto Thales", label)
    arrow(draw, (330, 240), (385, 240)); arrow(draw, (655, 240), (710, 240)); arrow(draw, (980, 240), (1035, 240)); arrow(draw, (1305, 240), (1360, 240))
    draw.rounded_rectangle((100, 430, 1500, 575), radius=18, fill=(235, 248, 240), outline=(157, 204, 175), width=2)
    centered_text(draw, (135, 450, 1465, 555), "During the write freeze, rollback is simple: keep the gateway pointed at the original Voltage table.\nDiscard or quarantine the failed Thales copy. The original data remains untouched for comparison and restore.", small, gray)
    draw.rounded_rectangle((100, 635, 1500, 790), radius=18, fill=(248, 242, 236), outline=(219, 174, 139), width=2)
    centered_text(draw, (135, 655, 1465, 770), "Important limit: after the gateway accepts new Thales writes, the Voltage copy becomes stale.\nA later rollback requires change replay, dual-write, reverse conversion, or a new maintenance window; it is no longer just a routing switch.", small, gray)
    image.save(BIG_BANG_DIAGRAM)


def ensure_dual_read_diagram():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1600, 900), "white")
    draw = ImageDraw.Draw(image)
    title = diagram_font(34, bold=True)
    label = diagram_font(21, bold=True)
    small = diagram_font(17)
    navy, gray, blue, legacy, target, teal = (23, 54, 93), (74, 85, 104), (27, 106, 170), (148, 61, 24), (22, 101, 52), (14, 116, 144)
    draw.text((60, 34), "Dual read with provider/version metadata", font=title, fill=navy)
    draw.text((60, 85), "Old and new protected values coexist safely because every stored value identifies its protection provider or version.", font=small, fill=gray)
    rounded_box(draw, (80, 185, 380, 310), blue, navy, "Application\nread or reveal request", label)
    rounded_box(draw, (555, 170, 1045, 330), navy, navy, "Gateway or translation service\nkeeps the existing API contract", label)
    rounded_box(draw, (575, 435, 1025, 570), teal, navy, "Read record and inspect\nprovider/version metadata", label)
    rounded_box(draw, (140, 690, 520, 815), legacy, navy, "Legacy value: route to Voltage\nreveal response returned", label)
    rounded_box(draw, (1080, 690, 1460, 815), target, navy, "Thales value: route to Thales\nreveal response returned", label)
    arrow(draw, (380, 247), (555, 247)); arrow(draw, (800, 330), (800, 435)); arrow(draw, (650, 570), (330, 690)); arrow(draw, (950, 570), (1270, 690))
    draw.text((185, 635), "legacy provider/version", font=small, fill=legacy)
    draw.text((1105, 635), "Thales provider/version", font=small, fill=target)
    draw.rounded_rectangle((95, 360, 1505, 405), radius=10, fill=(235, 248, 240), outline=(157, 204, 175), width=2)
    centered_text(draw, (120, 367, 1480, 398), "New writes can move to Thales by application wave and are stored with the Thales provider/version. A background batch converts legacy records and handles the remaining delta.", small, gray)
    image.save(DUAL_READ_DIAGRAM)


def ensure_shadow_store_diagram():
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", (1600, 900), "white")
    draw = ImageDraw.Draw(image)
    title = diagram_font(34, bold=True)
    label = diagram_font(21, bold=True)
    small = diagram_font(17)
    navy, gray, blue, legacy, target, teal = (23, 54, 93), (74, 85, 104), (27, 106, 170), (148, 61, 24), (22, 101, 52), (14, 116, 144)
    draw.text((60, 34), "Shadow column or parallel store: keep old and new values separate", font=title, fill=navy)
    draw.text((60, 85), "The application and gateway read a defined authoritative value while both forms are retained during validation.", font=small, fill=gray)
    rounded_box(draw, (80, 180, 380, 305), blue, navy, "Application\nread or write request", label)
    rounded_box(draw, (540, 165, 1060, 320), navy, navy, "Gateway or translation service\ncontrols the migration rules", label)
    rounded_box(draw, (100, 550, 625, 755), legacy, navy, "Existing column or store\nlegacy Voltage-protected value\nused for fallback and comparison", label)
    rounded_box(draw, (975, 550, 1500, 755), target, navy, "New column or store\nThales-protected value\nbecomes authoritative by phase", label)
    arrow(draw, (380, 242), (540, 242)); arrow(draw, (690, 320), (360, 550)); arrow(draw, (910, 320), (1240, 550))
    draw.rounded_rectangle((400, 405, 1200, 485), radius=14, fill=(234, 244, 251), outline=(184, 204, 221), width=2)
    centered_text(draw, (425, 415, 1175, 475), "A conversion process reveals the legacy value, protects it with Thales, writes the new value, and records validation status before consumers move to the target column or store.", small, gray)
    image.save(SHADOW_STORE_DIAGRAM)


def add_gateway_diagram(doc):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.add_run().add_picture(str(GATEWAY_DIAGRAM), width=Inches(6.85))
    caption = doc.add_paragraph()
    caption.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption.paragraph_format.space_after = Pt(8)
    add_text(caption, "Figure 2. Read and reveal routing through a gateway or translation service", italic=True, color=(74, 85, 104), size=8.5)


def add_diagram(doc, path, caption, width=6.85):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.add_run().add_picture(str(path), width=Inches(width))
    caption_p = doc.add_paragraph()
    caption_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    caption_p.paragraph_format.space_after = Pt(8)
    add_text(caption_p, caption, italic=True, color=(74, 85, 104), size=8.5)


def build_docx():
    ensure_gateway_diagram()
    ensure_facade_sequence_diagram()
    ensure_options_diagram()
    ensure_big_bang_diagram()
    ensure_dual_read_diagram()
    ensure_shadow_store_diagram()
    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.7)
    section.bottom_margin = Inches(0.65)
    section.left_margin = Inches(0.75)
    section.right_margin = Inches(0.75)

    styles = doc.styles
    styles["Normal"].font.name = "Aptos"
    styles["Normal"]._element.rPr.rFonts.set(qn("w:ascii"), "Aptos")
    styles["Normal"]._element.rPr.rFonts.set(qn("w:hAnsi"), "Aptos")
    styles["Normal"].font.size = Pt(10.5)
    for style_name in ("Title", "Heading 1", "Heading 2"):
        styles[style_name].font.name = "Aptos Display" if style_name == "Title" else "Aptos"
        styles[style_name]._element.rPr.rFonts.set(qn("w:ascii"), styles[style_name].font.name)
        styles[style_name]._element.rPr.rFonts.set(qn("w:hAnsi"), styles[style_name].font.name)
        styles[style_name].font.color.rgb = RGBColor(0, 0, 0)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.LEFT
    add_text(title, "Voltage to Thales Token Migration: Manager Guide", bold=True, size=25)
    subtitle = doc.add_paragraph()
    subtitle.paragraph_format.space_after = Pt(18)
    add_text(subtitle, "Confirm scope, select a migration pattern, and reduce delivery risk", color=(74, 85, 104), size=13)

    heading(doc, "Start with the Real Scope")
    body(doc, "The number of applications that mention sensitive data is not the number of applications that need migration changes. In multi-tier systems, user interfaces often only collect or display data; shared services, databases, event producers, and batch jobs usually own the protection and reveal behavior. Validate the scope before estimating applications, staffing, or dates.")
    body(doc, "Run the scanner in PQC mode to find likely Voltage, SecureData, SimpleAPI, and customer-owned wrapper references. Run it in PII mode to identify sensitive fields, tables, data-access code, and likely change owners. Review both outputs with application and data owners before selecting a migration pattern.")

    heading(doc, "Plain-Language Terms")
    add_table(doc,
        ["Term", "Meaning"],
        [
            ["Gateway or translation service", "A controlled API entry point that preserves existing application calls while it routes requests to Voltage or Thales during the transition."],
            ["Provider/version metadata", "A small stored indicator that identifies whether Voltage or Thales created a protected value, allowing safe reveal routing."],
            ["Historical conversion", "A controlled process that reveals a legacy value through Voltage, immediately protects it through Thales, validates it, and records the result."],
        ],
        widths=[2.0, 5.8],
    )

    heading(doc, "Executive Recommendation")
    body(doc, "For high-availability applications, use a phased migration with explicit token-provider or token-version metadata, a gateway or translation service where it meaningfully reduces application change, and a controlled background conversion process. Keep legacy reveal capability available until reconciliation confirms that no legacy-protected records remain.")
    body(doc, "Avoid redirecting all new protect calls to the target service while historical records remain in a non-identifiable legacy format. If the two token formats are incompatible, every read and write path needs deterministic routing or a synchronized cutover window.")

    heading(doc, "What Needs to Be Planned")
    body(doc, "A tokenization migration is not a single API refactoring task. It combines policy and behavior validation, application and API work, database and metadata design, and historical-data conversion. A gateway or translation service can reduce immediate application change, but it does not by itself convert stored data or resolve mixed-provider values.")
    add_table(doc,
        ["Workstream", "What changes", "Why it matters"],
        [
            ["Policy and behavior", "Algorithms, alphabets, lengths, tweaks, keys, determinism, authorization, and formatting behavior.", "A target service can be correctly configured yet still produce values that differ from the legacy service or alter query and validation behavior."],
            ["Application and API contract", "Endpoints, request and response schemas, wrappers, dependencies, error handling, and caller rollout.", "A temporary gateway or translation service can preserve the legacy caller contract while teams move to a native target API over time."],
            ["Historical data", "Stored protected values, indexes, joins, downstream feeds, archives, batches, and data-quality reconciliation.", "Existing values must be revealed by the owning legacy path and protected by the target path under controlled security and rollback procedures."],
        ],
        widths=[1.45, 2.65, 3.1],
    )

    heading(doc, "What Automation Can and Cannot Do")
    body(doc, "There is no universal migration kit that can safely translate every third-party protection API and historical value without domain-specific configuration. Tokenization and format-preserving protection often depend on proprietary behavior, including policy settings, alphabets, tweaks, key scope, and vault or vaultless semantics.")
    body(doc, "Automation can still provide significant value. An API mapping tool, scanner, or AI-assisted refactoring workflow can identify legacy calls, create a candidate mapping from legacy request and response schemas to target schemas, update imports and wrapper calls, and generate unit-test scaffolding. Every generated change must be reviewed and tested against approved known-answer cases. The migration tool should never be assumed to infer key management, authorization, or protected-value compatibility correctly without explicit configuration and human approval.")

    heading(doc, "Recommended Gateway or Translation-Service Sequence")
    body(doc, "The following sequence uses a gateway or translation service to preserve existing calls while making the data-state dependency explicit. It is a recommended starting model when many applications share a legacy API contract and availability requirements are high.")
    add_table(doc,
        ["Phase", "Purpose and activities", "Key dependency and exit condition"],
        [
            ["1. Replicate and validate policy behavior", "Configure the target policies and test the expected format, alphabet, length, tweak, deterministic behavior, access model, and error behavior against representative legacy cases.", "Do not assume matching FPE family names are sufficient. Exit only with an approved compatibility matrix and a migration classification for each data domain."],
            ["2. Deploy gateway in passthrough mode", "Expose the legacy endpoint contract through Apigee, Azure API Management, AWS API Gateway with Lambda, Kong, Tyk, MuleSoft, or an internal service. Initially route requests to the legacy service without changing protection behavior.", "Prove the gateway does not break callers or service levels. Exit with authenticated, observable, highly available passthrough traffic and rollback capability."],
            ["3. Convert historical data", "Run a controlled batch process: reveal with the legacy owner, protect with the target owner, validate the result, and update the system of record. Use a throttled batch, retry handling, and an exception queue.", "A batch alone is not enough while writes continue. Exit with a delta strategy for records created or modified during conversion and reconciled conversion evidence."],
            ["4. Enable translation and controlled target writes", "Map the legacy request and response schema to the target API at the gateway, shared service, or data-access layer. Route reads according to stored provider/version metadata. Move new writes only when deterministic routing is available.", "If a discriminator cannot be persisted, retain legacy writes until a synchronized cutover. Exit with successful mixed-state tests and approved production thresholds."],
            ["5. Modernize applications and retire temporary routing", "Move application teams from the temporary legacy contract to the native target contract in planned waves. Remove legacy translation only after all callers and data domains complete the exit criteria.", "Exit with zero legacy values or an approved exception register, all callers migrated, and legacy credentials and infrastructure decommissioned."],
        ],
        widths=[1.1, 3.35, 2.75],
    )
    add_diagram(doc, FACADE_SEQUENCE_DIAGRAM, "Figure 1. Recommended gateway or translation-service sequence")

    heading(doc, "Historical Data Conversion and the Delta Problem")
    body(doc, "Historical data conversion normally follows this controlled flow: reveal the legacy-protected value, keep plaintext only in approved process memory or other approved transient handling, protect the value using the target service, validate the expected business behavior, and update the authoritative record. The process must avoid logging plaintext or writing it to unapproved intermediate stores.")
    body(doc, "The important complication is the delta: applications may continue to create or update values while the bulk conversion is running. The program must choose one of three controls: persist provider/version metadata and permit controlled coexistence; dual-write or capture changes for a final delta conversion; or establish a write freeze and synchronized cutover. Without one of these controls, a successful batch can still leave the database in an unsafe or unexplainable mixed state.")

    heading(doc, "How the Gateway Handles Read and Reveal Requests")
    body(doc, "When an application sends a legacy-shaped reveal or detokenize request, the gateway should act as an intelligent router rather than blindly translating every request to the target service. It identifies the stored value's provider or version, routes legacy values to the legacy reveal path, and maps target values to the target request and response contract.")
    body(doc, "Provider or version metadata stored with the record is the preferred routing input. A token length, prefix, or character-pattern rule can be used only when it is proven stable, non-overlapping, and compatible with every consuming application. The diagram shows the read and reveal path. New protect or write requests require a separate decision: direct them to the target only when the chosen data-state strategy can identify the provider for every stored value.")
    add_gateway_diagram(doc)

    heading(doc, "Core Assumptions and Questions to Resolve")
    for item in [
        "Legacy Voltage and target Thales protected values may not be interchangeable, even if both preserve the same overall field format.",
        "Historical records can be revealed by the legacy service under approved controls during the migration period.",
        "Each data domain has an identified business owner, technical owner, and authoritative system of record.",
        "The program can add metadata, a shadow column, a sidecar mapping table, or another reliable discriminator when needed.",
        "Security, legal, and compliance stakeholders will approve any temporary plaintext handling required for controlled conversion.",
    ]:
        add_bullet(doc, item)
    body(doc, "Resolve these questions before selecting a pattern: Are outputs distinguishable without metadata? Can a provider/version field be added? Does the field participate in a unique index, lookup, join, or external contract? Is encryption deterministic? Are all write paths known? Is a maintenance window acceptable? What recovery point and rollback time are required?")

    heading(doc, "Migration Options")
    add_table(doc,
        ["Option", "When it fits", "Advantages", "Primary risks"],
        [
            ["1. Compatibility assessment only", "Policies or protected outputs are proven interoperable, or no stored historical values need conversion.", "Lowest change volume; validates facts before a migration design is chosen.", "Rarely sufficient for proprietary FPE or tokenization; false assumptions can create data-access failures."],
            ["2. Big bang conversion", "A bounded data set, acceptable outage, and strong rollback capability exist.", "Single end state; no extended dual-read period.", "Downtime, batch failure, plaintext handling, and difficult rollback at volume."],
            ["3. Dual-read with discriminator", "High availability is required and legacy and target formats can coexist safely with explicit routing.", "Incremental conversion; low outage risk; targeted rollback for individual records.", "Temporary dual-service operation; metadata and reconciliation discipline are mandatory."],
            ["4. Gateway-led dual-read transition", "Many applications call a common legacy API and the gateway can preserve contracts while migration proceeds.", "Reduces application change waves; centralizes routing, audit, throttling, and cutover control.", "Gateway can become a critical dependency; complex transformations or hidden callers may bypass it."],
            ["5. Shadow column or parallel store", "Schema change is feasible and the field supports careful parallel validation.", "Safest data comparison and rollback posture; keeps old and new values separate during validation.", "More database and application changes; requires clear source-of-truth rules and cleanup."],
        ],
        widths=[1.35, 1.65, 2.0, 2.0],
    )

    heading(doc, "What Each Option Actually Does")
    option_explanations = [
        ("Option 1 Compatibility assessment only", "This is the discovery and proof phase. Teams compare legacy and target behavior for the exact policies, data types, and application use cases in scope. It can avoid unnecessary migration work if a supported interoperability path exists, but it should not be mistaken for a data conversion strategy when stored values must change."),
        ("Option 2 Big bang conversion", "All applications stop writing for a defined window. A controlled batch reveals legacy values, protects them with the target service, validates the converted records, and then switches reads and writes to the target. It produces a clean single-provider end state quickly, but depends on a proven full-volume conversion, outage approval, and a credible rollback plan."),
        ("Option 3 Dual read with discriminator", "The application or shared data-access layer keeps both reveal capabilities active. Every protected value carries a provider/version indicator, so reads route to the correct service. New writes can move to the target by wave, while a background job converts historical records and a final sweep handles values that are rarely accessed."),
        ("Option 4 Gateway-led dual-read transition", "A gateway or shared translation service accepts the existing legacy API contract, initially in passthrough mode. It later normalizes requests and responses while routing reads based on provider/version metadata. This lets most callers stay unchanged during the data conversion, then allows application teams to adopt the target API on their own release schedule."),
        ("Option 5 Shadow column or parallel store", "The database temporarily keeps legacy and target protected values separate, either in an additional column or a controlled parallel data store. Applications and downstream consumers move to the target value in planned stages. This adds schema work, but is the clearest option when exact-match search, unique keys, replication, analytics, or external contracts make a mixed in-place field too risky."),
    ]
    for option_title, option_text in option_explanations:
        heading(doc, option_title, level=2)
        body(doc, option_text)
        if option_title == "Option 2 Big bang conversion":
            add_diagram(doc, BIG_BANG_DIAGRAM, "Figure 3. Big bang conversion data flow")
        elif option_title == "Option 3 Dual read with discriminator":
            add_diagram(doc, DUAL_READ_DIAGRAM, "Figure 4. Dual-read data flow with provider/version metadata")
        elif option_title == "Option 5 Shadow column or parallel store":
            add_diagram(doc, SHADOW_STORE_DIAGRAM, "Figure 5. Shadow-column or parallel-store data flow")

    heading(doc, "Recommended Strategy for Most High Availability Programs")
    heading(doc, "Phased compatibility migration", level=2)
    body(doc, "Use a gateway, shared service, or data-access routing layer only as a transition mechanism, not as a substitute for data-state management. The routing layer can preserve the legacy API contract where useful, but the database and service layer must know which provider owns a stored protected value.")
    add_number(doc, "Inventory the data domains, APIs, batch jobs, event streams, reports, and downstream consumers that create, store, search, reveal, or forward protected values.")
    add_number(doc, "Choose a reliable discriminator. Prefer an explicit provider/version field or a sidecar mapping table. Do not rely on length or character-pattern inference unless it is proven stable and cannot collide.")
    add_number(doc, "Deploy dual-read behavior. Route legacy values to the legacy reveal path and target values to the target reveal path. Record provider/version on every new or converted value.")
    add_number(doc, "Choose the write strategy per application wave. Either begin new writes to the target service with explicit versioning, or keep writes on the legacy service until a synchronized cutover is ready.")
    add_number(doc, "Convert historical values in controlled batches, reconcile counts and business keys, and retain evidence of success, exception, and retry handling.")
    add_number(doc, "Cut over remaining writes and reads only after the exception backlog reaches zero and acceptance criteria are met. Decommission legacy access only after the defined retention and rollback period.")

    heading(doc, "Risk Treatment by Option")
    details = [
        ("Option 1 Compatibility assessment only", "Use this as the first technical gate, not as an assumed migration approach. Build a test matrix for each data type, protection policy, alphabet, tweak, length, deterministic behavior, key scope, and external lookup behavior. If output compatibility is not proven, plan a conversion pattern.", "Risk treatment: retain test evidence, reject format-only assumptions, and involve the legacy vendor where the historical-token interpretation is proprietary."),
        ("Option 2 Big bang conversion", "Reveal legacy values, protect them with the target service, validate results, and switch applications during a controlled maintenance window. It is suitable for small or non-continuously updated datasets, or where a synchronized outage is already planned.", "Risk treatment: create immutable backup and restore plans, establish a strict write freeze, test throughput on representative volume, use encrypted staging only when required and approved, and define row-level failure handling rather than treating the batch as all-or-nothing."),
        ("Option 3 Dual-read with discriminator", "Keep both reveal paths available. Store a provider/version indicator with each protected value, or use a tested sidecar lookup. On reads, route based on the discriminator. On update or scheduled batch conversion, reveal with the owning provider and protect with the target provider.", "Risk treatment: do not rely on heuristics for indistinguishable formats; add metrics for legacy-versus-target inventory; enforce a conversion deadline so rarely accessed records do not remain indefinitely."),
        ("Routing-layer implementation", "Expose legacy-compatible endpoints through Apigee, Azure API Management, AWS API Gateway plus Lambda, Kong, MuleSoft, Tyk, Axway, IBM API Connect, an internal shared service, or a data-access component. The routing layer can route by token version and normalize request and response contracts while application teams migrate in waves.", "Risk treatment: keep transformation logic small and testable; authenticate and authorize the routing layer; avoid passing sensitive values to untrusted policy scripts; provide high availability, rate limits, tracing, and a bypass plan where it is production-critical."),
        ("Option 5 Shadow column or parallel store", "Write a target-protected value into a new column or controlled parallel store while retaining the legacy value during a validation period. This is especially useful when query semantics, joins, indexes, or downstream replication need careful verification.", "Risk treatment: define which value is authoritative at each phase; prevent consumers from reading the wrong column; validate replication, CDC, analytics, and archival paths; remove the legacy field only after retention and reconciliation obligations are complete."),
    ]
    for title_text, explanation, treatment in details:
        heading(doc, f"{title_text} risk treatment", level=2)
        body(doc, explanation)
        p = doc.add_paragraph()
        p.paragraph_format.space_after = Pt(6)
        add_text(p, "Risk treatment: ", bold=True)
        add_text(p, treatment.replace("Risk treatment: ", ""))

    heading(doc, "When New Values Start Using Thales")
    body(doc, "The most important operational decision is when to move new writes. The answer depends on whether old and new values can safely coexist and be identified.")
    add_table(doc,
        ["Condition", "Recommended write behavior", "Why"],
        [
            ["Explicit provider/version metadata is available", "New writes may move to the target service by application wave. Persist the target version with every new value.", "Reads can route deterministically while historical conversion catches up."],
            ["Formats are distinguishable and the distinction is contract-safe", "Use gateway or shared-service routing, but still prefer persisted metadata for durable evidence.", "Format rules alone can break as policies, lengths, or integrations evolve."],
            ["Formats are indistinguishable or a discriminator cannot be added", "Keep new writes on the legacy service until historical conversion and the cutover switch can be synchronized.", "Blindly mixing values in one field makes reveal routing unsafe."],
            ["Schema changes are feasible", "Use a shadow column or mapping table for the migration period.", "It gives the strongest rollback, comparison, and reconciliation posture."],
        ],
        widths=[2.05, 2.2, 2.75],
    )

    heading(doc, "Gateway and Translation-Service Choices")
    body(doc, "The gateway should be selected based on the hosting model, existing enterprise standard, required transformation complexity, and operational ownership. Avoid introducing a new gateway product solely for this migration unless its capabilities materially reduce risk or serve a broader strategic need.")
    add_table(doc,
        ["Environment", "Typical choice", "Strengths", "Tradeoffs"],
        [
            ["Google Cloud", "Apigee", "Mature API management, policy controls, analytics, and legacy API routing support.", "Can add licensing and operational complexity; complex transformations need disciplined testing."],
            ["Azure", "Azure API Management", "Native Azure integration, policy engine, private networking options, and centralized API control.", "Complex stateful transformations may be better implemented in a backend service than policy expressions."],
            ["AWS", "API Gateway with Lambda or service integration", "Managed routing and scaling; Lambda can host controlled transformation logic.", "Additional cold-start, observability, and operational considerations; avoid embedding long-lived migration state in request handlers."],
            ["Multi-cloud or Kubernetes", "Kong or Tyk", "Portable deployment, plugin or middleware model, close placement to workloads.", "Requires platform ownership, patching, plugin governance, and HA design."],
            ["Complex enterprise integration", "MuleSoft, Axway, or IBM API Connect", "Strong mapping, governance, and enterprise integration capabilities.", "Can be heavier and more expensive than needed for simple API contract translation."],
            ["Existing shared service layer", "Internal compatibility service", "Often the clearest choice when domain logic, token metadata, and auditing already live in a shared backend.", "Requires application engineering capacity and a production support model."],
        ],
        widths=[1.25, 1.4, 2.35, 2.0],
    )

    heading(doc, "Cross Team Responsibilities")
    add_table(doc,
        ["Team", "Primary responsibilities", "Key dependencies"],
        [
            ["Program and architecture", "Own decision record, scope, migration waves, exception policy, and acceptance gates.", "Confirmed inventory, business owners, and target architecture."],
            ["Security administrators", "Configure target policies, keys, access sets, audit settings, and break-glass controls.", "Approved data classification, target policy design, and least-privilege identities."],
            ["Application developers", "Implement or validate gateway/shared-service/data-access routing, version persistence, write behavior, and error handling.", "API contracts, security endpoints, schema decision, and test data."],
            ["DBAs and data engineering", "Identify tables, indexes, constraints, batch windows, backups, schema changes, and reconciliation queries.", "Data inventory, field mapping, provider/version design, and performance targets."],
            ["DevOps and platform", "Deploy gateway or services, manage secrets, network paths, observability, resiliency, scaling, and release automation.", "Approved topology, service identities, firewall/DNS rules, and monitoring requirements."],
            ["Testing and quality", "Create functional, regression, volume, negative, rollback, and reconciliation test evidence.", "Stable environments, known test vectors, and defined acceptance criteria."],
            ["Operations and support", "Runbook ownership, alert routing, incident response, cutover support, and decommission evidence.", "Monitoring dashboards, escalation paths, and final operating model."],
        ],
        widths=[1.25, 3.25, 2.5],
    )

    heading(doc, "Minimum Acceptance Evidence")
    for item in [
        "Compatibility test results for each policy, data type, and token behavior that will be migrated.",
        "Schema or mapping design showing how provider/version is persisted and how legacy values are identified.",
        "End-to-end test evidence for protect, reveal, legacy read, target read, error handling, and authorization boundaries.",
        "Batch reconciliation report showing source rows, converted rows, failures, retries, and unresolved exceptions.",
        "Performance evidence for normal traffic and migration batch load, including gateway, application, database, and target service latency.",
        "Approved rollback plan, cutover plan, support runbook, and legacy decommission checklist.",
    ]:
        add_bullet(doc, item)

    heading(doc, "Decision Summary")
    body(doc, "Use a compatibility assessment first. For most production systems, select a phased dual-read migration with explicit provider/version metadata, using a gateway, shared service, or data-access routing layer where it reduces application change. Use a big bang conversion only when a bounded outage and tested rollback are acceptable. Use a shadow column or parallel store when query behavior, referential integrity, or audit requirements make in-place coexistence too risky.")

    for section in doc.sections:
        footer = section.footer
        p = footer.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        add_text(p, "Voltage to Thales Token Migration Options", color=(102, 112, 133), size=8)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    doc.save(DOCX_OUT)


def build_html():
    html = r'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Voltage to Thales Token Migration Runbook</title>
  <style>
    :root { --ink:#172033; --muted:#596579; --brand:#0c4a6e; --soft:#eaf4fb; --line:#d7e0ea; --risk:#9a3412; --good:#166534; }
    * { box-sizing:border-box; }
    body { font-family:"Segoe UI", Arial, sans-serif; margin:0; background:#eef3f8; color:var(--ink); line-height:1.55; }
    main { max-width:1120px; margin:0 auto; background:#fff; padding:44px 52px 70px; min-height:100vh; }
    h1,h2,h3 { color:#102a43; line-height:1.18; }
    h1 { font-size:32px; margin:0 0 10px; }
    h2 { font-size:23px; margin:38px 0 12px; border-bottom:1px solid var(--line); padding-bottom:8px; }
    h3 { font-size:17px; margin:24px 0 8px; }
    p { margin:0 0 12px; color:var(--muted); }
    .lede { font-size:16px; max-width:900px; }
    .notice { margin:20px 0; padding:14px 18px; background:var(--soft); border-left:4px solid var(--brand); color:#254057; }
    .grid { display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin:20px 0; }
    .card { border:1px solid var(--line); padding:16px; border-radius:8px; }
    .card strong { display:block; color:var(--brand); margin-bottom:5px; }
    table { width:100%; border-collapse:collapse; margin:15px 0 20px; font-size:13px; }
    th,td { border:1px solid var(--line); text-align:left; vertical-align:top; padding:10px; }
    th { background:#17365d; color:#fff; font-weight:600; }
    tr:nth-child(even) td { background:#f8fbfe; }
    ul,ol { color:var(--muted); padding-left:24px; }
    li { margin:6px 0; }
    code { background:#eef2f6; padding:1px 4px; border-radius:3px; }
    pre { overflow:auto; margin:14px 0; padding:14px; border-radius:7px; background:#102a43; color:#edf5fb; font:13px/1.5 Consolas,"Courier New",monospace; }
    pre code { padding:0; background:transparent; color:inherit; }
    .tag { display:inline-block; font-weight:600; color:#fff; background:var(--brand); border-radius:99px; padding:2px 8px; font-size:11px; margin-right:5px; }
    .risk { color:var(--risk); font-weight:600; }
    .good { color:var(--good); font-weight:600; }
    .diagram { display:block; width:100%; max-width:900px; margin:18px auto 10px; border:1px solid var(--line); border-radius:8px; }
    .caption { font-size:12px; text-align:center; color:var(--muted); }
    @media print { body { background:#fff; } main { max-width:none; padding:0; } h2 { break-after:avoid; } table { break-inside:auto; } tr { break-inside:avoid; } }
  </style>
</head>
<body>
<main>
  <h1>Voltage to Thales Token Migration Runbook</h1>
  <p class="lede">A cross-team runbook for a controlled migration of stored and in-flight protected values. It assumes legacy and target values may be incompatible and establishes the tasks, dependencies, evidence, and decision gates required to operate both safely during transition.</p>

  <div class="notice"><strong>Primary operating rule:</strong> Do not route new protect requests to the target service while historical legacy values remain in the same logical field unless each stored value can be routed deterministically to the correct reveal service. Prefer an explicit provider or version field over a format heuristic.</div>

  <h2>0. Confirm scope before designing migration</h2>
  <p>Run the scanner in <code>pqc</code> mode first to identify likely Voltage, SecureData, SimpleAPI, and customer-wrapper references. Run it in <code>pii</code> mode as well to identify the fields, tables, and data-access code that may need protection. The two reports answer different questions: the PQC scan helps find the current protection implementation; the PII scan helps find the data and the business/data-access owners.</p>
  <pre><code>python app.py C:\yourproject\source --scan pqc --html-out reports\voltage-reference-report.html --json-out reports\voltage-reference-report.json --quiet
python app.py C:\yourproject\source --scan pii --custom-patterns config\pii\examples\custom-patterns.example.json --html-out reports\pii-impact-report.html --json-out reports\pii-impact-report.json --include-file-reports --quiet</code></pre>
  <p>Review customer-owned wrappers before assuming the scan is complete. If the application hides Voltage calls behind local helpers, add narrow package, class, method, and route identifiers to the scanner configuration. Avoid generic words such as <code>protect</code> or <code>token</code>, which create noise.</p>

  <h2>1. Decide where routing logic will live</h2>
  <p>A <strong>gateway or translation service</strong> is a controlled API entry point between applications and the protection services. It can keep an existing application API contract stable while the program changes routing behind it. It is an implementation choice, not a separate migration pattern: dual-read and shadow designs need routing logic, which can live in an enterprise gateway, a shared application service, or a data-access component. A big bang conversion does not require a gateway, although one can simplify cutover, monitoring, and rollback.</p>
  <p>If a gateway is selected, deploy it early in passthrough mode with authentication, authorization, observability, high availability, and rollback before asking application teams to change behavior.</p>
  <img class="diagram" src="assets/compatibility-facade-sequence.png" alt="Five-phase gateway or translation-service sequence: validate, passthrough, convert, translate, and modernize.">
  <p class="caption">The gateway or translation service is introduced before conversion, then removed or simplified after callers adopt the target contract.</p>

  <h2>2. Select the migration pattern</h2>
  <p>Choose the pattern based on permitted outage, ability to store provider/version metadata, schema-change flexibility, data volume, and rollback tolerance. The following flows show what each choice actually does.</p>
  <table>
    <thead><tr><th>Pattern</th><th>Use when</th><th>Decision gate</th><th>Risk controls</th></tr></thead>
    <tbody>
      <tr><td>Big bang conversion</td><td>Outage is acceptable and volume is bounded.</td><td>Write freeze, throughput test, backup restore test, rollback approval.</td><td>Immutable backup, row-level validation, strict maintenance window, approved plaintext controls.</td></tr>
      <tr><td>Dual read with discriminator</td><td>High availability is required and legacy plus target values can coexist safely.</td><td>Provider/version persistence is implemented and every reader honors it.</td><td>Explicit metadata, legacy inventory metrics, batch conversion, exception queue.</td></tr>
      <tr><td>Shadow column or parallel store</td><td>Schema change is possible and query, index, or downstream effects need careful validation.</td><td>Authoritative-value rules and consumer migration plan are approved.</td><td>Dual-write controls, reconciliation, CDC and analytics validation, cleanup plan.</td></tr>
    </tbody>
  </table>

  <h3>Big bang conversion</h3>
  <p>All application writes pause during a planned maintenance window. The conversion utility or controlled batch reveals legacy values through Voltage, protects them through Thales, validates the outcome, and then applications or an optional gateway resume reads and writes against Thales only. This is simplest to explain but has the greatest dependency on a tested batch, backup/restore, and business-approved outage.</p>
  <img class="diagram" src="assets/big-bang-conversion-flow.png" alt="Big bang flow: pause writes, reveal legacy values with Voltage, protect with Thales, validate, then resume all reads and writes through Thales.">

  <h3>Dual read with provider/version metadata</h3>
  <p>Old and new values temporarily live in the same logical data set. A provider or version flag travels with each value, so the gateway can send Voltage values to Voltage and Thales values to Thales. New writes can move to Thales in waves while a controlled batch converts historical records. This is generally the lowest-outage option, but requires metadata, reconciliation, and a firm plan to retire legacy values.</p>
  <img class="diagram" src="assets/dual-read-migration-flow.png" alt="Dual-read flow using provider or version metadata to route reads to Voltage or Thales.">

  <h3>Shadow column or parallel store</h3>
  <p>The database retains the legacy value and a separately stored Thales value during the transition. The gateway controls which value is authoritative. This is useful when search behavior, indexes, joins, replication, analytics, or external contracts make a mixed in-place field too risky. It adds schema and consumer work but provides strong comparison and rollback capability.</p>
  <img class="diagram" src="assets/shadow-store-migration-flow.png" alt="Shadow column flow keeping legacy Voltage and new Thales values separately during validation.">

  <h2>2.1 How routing selects a reveal path</h2>
  <p>A gateway, shared service, or data-access component can act as an intelligent router, not a blind translator. It accepts the existing request, uses persisted provider/version metadata to identify the owner of the stored value, then sends legacy values to Voltage and target values to Thales. This routing step is required for dual-read and shadow patterns, but it is not a migration pattern by itself.</p>
  <img class="diagram" src="assets/gateway-read-routing.png" alt="Read and reveal routing: a request is routed to the legacy Voltage or Thales reveal path using provider or version metadata.">
  <p class="caption">Read and reveal routing through a gateway, shared service, or data-access component.</p>
  <p><strong>Concrete example:</strong> an application calls <code>POST /customer-protection/reveal</code> with <code>customerId</code> and <code>field</code>. The routing layer loads <code>customer_profile.ssn_protection_provider</code> from the database. If it is <code>VOLTAGE</code>, it calls Voltage; if it is <code>THALES</code>, it calls Thales. The caller does not need to send the provider in the request because the database is the trusted source of truth.</p>

  <h2>2.2 Big bang resilience: retain the original Voltage copy</h2>
  <p>When disk capacity and change control allow it, a big bang conversion can write transformed Thales data into a separate table or database copy instead of overwriting the original Voltage table. Keep the original table read-only and preserve its Voltage tokens until reconciliation, business validation, and the rollback period are complete. During the write-freeze window, rollback is straightforward: keep the gateway pointed at the original Voltage-backed table and discard or quarantine the failed Thales copy.</p>
  <p><strong>Important limitation:</strong> once the gateway accepts new Thales writes, the Voltage copy is stale. Returning to the old table is no longer a safe rollback unless the program also has dual-write, change-data capture, a tested replay of the delta, reverse conversion, or another controlled maintenance window. Do not treat an old snapshot as a current production rollback target after writes resume.</p>

  <h2>2.3 Dual-read schema, payload, and rollback example</h2>
  <p>Provider/version metadata normally belongs in trusted persistent storage with the protected value. The application caller should send a business record identifier or token reference; the gateway should look up the provider/version itself. A caller-supplied provider flag must not be trusted unless it is validated against the stored record or a trusted signed event envelope.</p>
  <pre><code>-- One provider flag per protected field when fields can convert independently.
ALTER TABLE customer_profile
  ADD COLUMN ssn_protected_value VARCHAR(128),
  ADD COLUMN ssn_protection_provider VARCHAR(16) NOT NULL DEFAULT 'VOLTAGE',
  ADD COLUMN ssn_protection_version VARCHAR(32) NOT NULL DEFAULT 'voltage-v1';

ALTER TABLE customer_profile
  ADD CONSTRAINT ck_customer_ssn_provider
  CHECK (ssn_protection_provider IN ('VOLTAGE', 'THALES'));</code></pre>
  <p>A shared provider flag is acceptable only when all protected fields on the row are always converted as a single unit. Otherwise use a flag per protected field, or an external metadata table keyed by record and field.</p>
  <pre><code>// Preferred caller request: gateway performs the trusted lookup.
POST /customer-protection/reveal
{
  "customerId": "C12345",
  "field": "ssn"
}

// Gateway's internal record lookup result, not caller-controlled.
{
  "ssn_protected_value": "...",
  "ssn_protection_provider": "VOLTAGE",
  "ssn_protection_version": "voltage-v1"
}

// Event or cross-service envelope only when metadata must travel with a payload.
{
  "customerId": "C12345",
  "ssn": {
    "protectedValue": "...",
    "protectionProvider": "THALES",
    "protectionVersion": "thales-v2"
  }
}</code></pre>
  <p><strong>Dual-read rollback:</strong> stop new Thales writes, keep the gateway capable of routing both providers, and continue to reveal each record through the provider shown in trusted metadata. This preserves readability without changing data. Do not flip a record's provider flag back to <code>VOLTAGE</code> unless its value has actually been reconverted or restored; changing the flag alone would route the value to the wrong reveal service. Returning to a Voltage-only state later requires a reverse conversion or a restored/replayed data set.</p>

  <h2>2.4 Shadow column or parallel-store schema and rollback example</h2>
  <p>A shadow design keeps the two protected values separate. This is useful when a production field, query, index, or downstream interface cannot safely contain mixed providers. The authoritative-provider field tells the gateway which value is active; conversion status makes reconciliation visible.</p>
  <pre><code>-- Shadow-column variant.
ALTER TABLE customer_profile
  ADD COLUMN ssn_voltage_token VARCHAR(128),
  ADD COLUMN ssn_thales_token VARCHAR(135),
  ADD COLUMN ssn_authoritative_provider VARCHAR(16) NOT NULL DEFAULT 'VOLTAGE',
  ADD COLUMN ssn_conversion_status VARCHAR(24) NOT NULL DEFAULT 'NOT_STARTED';

ALTER TABLE customer_profile
  ADD CONSTRAINT ck_customer_ssn_authority
  CHECK (ssn_authoritative_provider IN ('VOLTAGE', 'THALES'));

-- Parallel-store alternative when source-table schema changes are not feasible.
CREATE TABLE customer_protection_value (
  customer_id VARCHAR(64) NOT NULL,
  field_name VARCHAR(64) NOT NULL,
  protection_provider VARCHAR(16) NOT NULL,
  protected_value VARCHAR(135) NOT NULL,
  conversion_status VARCHAR(24) NOT NULL,
  PRIMARY KEY (customer_id, field_name, protection_provider)
);</code></pre>
  <p><strong>Shadow rollback:</strong> leave both values intact and change the gateway's authoritative-provider rule back to <code>VOLTAGE</code> for records that still have a valid Voltage value. This is a low-risk rollback while the two values are kept synchronized or while writes are paused. If new Thales-only writes have been accepted, retain the Thales value and use a replay, dual-write, or reverse-conversion plan before declaring the Voltage value authoritative again.</p>

  <h2>3. Decide database and metadata changes</h2>
  <p>For each protected field, decide how the gateway will know whether the value belongs to Voltage or Thales. The preferred design is a provider/version column stored with the value. Alternatives include a controlled external mapping table when schema change is not practical, or a shadow column/parallel store. Confirm whether the selected Thales policy adds metadata or expands the protected value; the DBA must validate column lengths, indexes, constraints, replication, and downstream file or message formats before conversion.</p>

  <h2>4. Prepare Thales and supporting infrastructure</h2>
  <p>Review the CRDP best-practices guidance before code changes begin. Security administrators prepare the required CipherTrust Manager policies, keys, users or access sets, service identities, audit settings, endpoints, certificates, and network paths. DevOps prepares the gateway/runtime deployment, secrets management, monitoring, alerts, capacity, high availability, and rollback deployment path.</p>

  <h2>5. Build the application protection wrapper</h2>
  <p>Build or adopt a small shared wrapper around the Thales protect and reveal APIs. The wrapper should centralize endpoint configuration, authentication, policy selection, request/response mapping, provider/version handling, timeouts, retries, safe logging, metrics, and error translation. Application teams should call this wrapper or the gateway contract rather than duplicate security logic in each business service.</p>

  <h2>6. Start with a low-risk pilot application</h2>
  <p>Select an application with an identified owner, known data tables, manageable transaction volume, good test coverage, and a reversible release path. Use the pilot to validate latency, policy behavior, data conversion, support procedures, and the gateway contract before rolling the pattern across higher-risk applications.</p>

  <h2>7. Build and validate the legacy reveal utility</h2>
  <p>Build or reuse the approved utility that reveals existing Voltage-protected values. It must obtain plaintext only in approved transient memory, never log it, and immediately send it to the Thales protect operation or an approved protected handoff. Test error handling, retries, access authorization, audit events, and row-level exception capture before large-scale execution.</p>

  <h2>8. Run the initial data transformation</h2>
  <p>Use Thales Batch Data Transformation (BDT) or an approved Thales utility where it fits the data platform and migration pattern. The batch plan must define source scope, throttling, checkpointing, retry and dead-letter handling, reconciliation, the treatment of new or changed records during the run, and a rollback decision point. For dual-read patterns, the batch updates the Thales value/provider metadata while the gateway remains able to reveal legacy values.</p>

  <h2>9. Test, cut over, and reconcile</h2>
  <p>Execute functional, regression, performance, failure, authorization, rollback, and reconciliation testing. Reconcile both counts and business keys; a matching row count alone is not sufficient. Move applications in approved waves, monitor gateway and Thales behavior, and keep the legacy reveal path until the defined exit criteria and rollback window are complete.</p>

  <h2>10. Retire legacy use deliberately</h2>
  <p>Do not remove Voltage connectivity simply because the primary batch completed. Track remaining legacy values, rarely accessed records, inactive applications, archive paths, reports, and disaster-recovery copies. Retire legacy credentials, routes, policies, and infrastructure only after the exception inventory reaches zero or has an approved long-term treatment.</p>

  <h2>11. Team dependency map</h2>
  <table>
    <thead><tr><th>Team</th><th>Owns</th><th>Needs before starting</th><th>Provides to the next team</th></tr></thead>
    <tbody>
      <tr><td>Architecture and program</td><td>Run the PQC and PII scans; select the migration pattern; own scope, application waves, decision record, and acceptance criteria.</td><td>Business owner, source access, PII/data inventory, availability constraints.</td><td>Approved target pattern, RACI, wave plan, exception policy, and candidate applications.</td></tr>
      <tr><td>Security administrators</td><td>Prepare CipherTrust Manager policies, keys, access sets, service identities, audit controls, and break-glass access.</td><td>Data classification, policy mapping, environment list, and expected protect/reveal behavior.</td><td>Approved policy IDs, endpoint access, test credentials, audit procedure.</td></tr>
      <tr><td>DBA and data engineering</td><td>Confirm tables and columns; assess field expansion; add provider/version or shadow storage; plan BDT/batch conversion and reconciliation.</td><td>Authoritative tables, migration pattern, maintenance windows, policy format behavior.</td><td>Schema scripts, capacity plan, conversion queries, backup/restore evidence, reconciliation reports.</td></tr>
      <tr><td>Developers</td><td>Identify direct Voltage calls and customer wrappers; build gateway/wrapper integration, dual-read/write behavior, metadata handling, and safe errors.</td><td>Scanner findings, gateway contract, policy endpoints, schema decision, test vectors.</td><td>Deployable code, routing behavior, telemetry, error handling, and unit/integration tests.</td></tr>
      <tr><td>DevOps and platform</td><td>Deploy the gateway/service, network routes, secrets, certificates, monitoring, high availability, scaling, and rollback deployment.</td><td>Topology, DNS/firewall requirements, identities, SLOs, and target service capacity.</td><td>Ready environments, dashboards, alerts, deployment automation, and rollback procedure.</td></tr>
      <tr><td>Testing and quality</td><td>Test protect/reveal, legacy and Thales routing, conversion, regression, performance, failure, rollback, and reconciliation.</td><td>Stable environment, accepted test cases, masked test data, expected results.</td><td>Acceptance evidence and production-readiness recommendation.</td></tr>
      <tr><td>Operations and support</td><td>Support cutover, monitor routing and conversion metrics, handle incidents, accept handover, and verify legacy shutdown.</td><td>Runbook, dashboards, escalation model, known-error list, and legacy-retirement criteria.</td><td>Operational acceptance and decommission recommendation.</td></tr>
    </tbody>
  </table>

  <h2>3. Execution phases</h2>
  <h3>Phase 0  Governance and scope</h3>
  <ol>
    <li><span class="tag">Architecture</span>Identify the data domains, systems of record, legacy endpoints, target endpoints, application callers, batch jobs, events, and reports.</li>
    <li><span class="tag">DBA</span>Identify tables, columns, indexes, joins, constraints, replication, CDC, archival, and analytics consumers.</li>
    <li><span class="tag">Security</span>Confirm legal and compliance requirements for transient plaintext, audit retention, and service access.</li>
    <li><span class="tag">Program</span>Select a pattern and record why it meets availability and rollback requirements.</li>
  </ol>
  <p><strong>Exit evidence:</strong> signed scope, owner list, data-flow diagram, chosen migration pattern, and acceptance criteria.</p>

  <h3>Phase 1  Compatibility and data behavior assessment</h3>
  <ol>
    <li><span class="tag">Security and developers</span>Test legacy and target behavior for each relevant policy, alphabet, length, tweak, deterministic behavior, and reveal authorization pattern.</li>
    <li><span class="tag">DBA</span>Validate whether protected values are used in exact-match lookup, unique keys, joins, sort order, reports, or downstream data products.</li>
    <li><span class="tag">Testing</span>Build known-answer and negative test cases using approved non-production data.</li>
  </ol>
  <p><strong>Exit evidence:</strong> compatibility matrix, field-by-field migration classification, token-provider discriminator decision, and a list of unsupported assumptions.</p>

  <h3>Phase 2  Build the target foundation</h3>
  <ol>
    <li><span class="tag">Security</span>Create target policies, keys, service identities, least-privilege access, and audit settings.</li>
    <li><span class="tag">DevOps</span>Provide private network connectivity, DNS, secret storage, deployment pipeline, health checks, logs, metrics, and alerting.</li>
    <li><span class="tag">DBA</span>Add a provider/version field, sidecar table, or shadow column and prepare rollback scripts.</li>
    <li><span class="tag">Developers</span>Implement the gateway, wrapper, or shared service and make routing based on persisted metadata rather than token appearance alone.</li>
  </ol>
  <p><strong>Exit evidence:</strong> deployable non-production solution, schema scripts, endpoint access, monitoring dashboard, and code review approval.</p>

  <h3>Phase 3  Pilot dual read and controlled writes</h3>
  <ol>
    <li><span class="tag">Developers</span>Enable dual-read routing for a pilot domain. If metadata is available, begin target writes only for the approved pilot wave.</li>
    <li><span class="tag">DBA</span>Start a throttled conversion batch with retry and dead-letter handling.</li>
    <li><span class="tag">Testing</span>Exercise legacy reads, target reads, target writes, mixed-record scenarios, access-denied behavior, timeout behavior, and rollback.</li>
    <li><span class="tag">DevOps</span>Observe gateway latency, service errors, network errors, database impact, and batch throughput.</li>
  </ol>
  <p><strong>Exit evidence:</strong> pilot reconciliation, zero unhandled conversion failures, performance within threshold, and production go or no-go approval.</p>

  <h3>Phase 4  Migration waves</h3>
  <ol>
    <li>Move applications or data domains in small, reversible waves.</li>
    <li>For every wave, reconcile source count, converted count, exceptions, retry count, and legacy-versus-target inventory.</li>
    <li>Keep legacy reveal access only for values identified as legacy. Do not allow a blind target reveal attempt for an unknown value.</li>
    <li>Publish a daily status including conversion rate, exception backlog, latency, error rate, and application adoption.</li>
  </ol>
  <p><strong>Exit evidence:</strong> wave reconciliation report, application signoff, resolved exceptions, and operational metrics.</p>

  <h3>Phase 5  Final cutover and decommission</h3>
  <ol>
    <li>Verify the legacy-value inventory is zero or formally accepted as an exception set with a defined retention plan.</li>
    <li>Switch any remaining write paths to the target service.</li>
    <li>Run final end-to-end, rollback-window, and access-control validation.</li>
    <li>After the approved rollback and retention period, disable legacy service identities, keys, proxy routes, and infrastructure.</li>
  </ol>
  <p><strong>Exit evidence:</strong> final reconciliation, decommission checklist, security approval, and operational handover.</p>

  <h2>4. Required test coverage</h2>
  <div class="grid">
    <div class="card"><strong>Functional</strong>Protect, reveal, authorization, invalid token, malformed request, and policy-denied behavior.</div>
    <div class="card"><strong>Data integrity</strong>Record counts, business keys, foreign keys, lookup behavior, downstream replication, and analytics consumption.</div>
    <div class="card"><strong>Resilience</strong>Legacy outage, target outage, gateway failure, retry behavior, partial batch failure, and rollback.</div>
    <div class="card"><strong>Performance</strong>Normal traffic, batch load, concurrent reveal traffic, latency, database pressure, and gateway throughput.</div>
    <div class="card"><strong>Security</strong>Least privilege, secret rotation, audit events, plaintext exposure controls, and logging redaction.</div>
    <div class="card"><strong>Operations</strong>Alerts, dashboards, support ownership, escalation, and runbook execution rehearsal.</div>
  </div>

  <h2>5. Risks and controls</h2>
  <table>
    <thead><tr><th>Risk</th><th>Why it matters</th><th>Control</th></tr></thead>
    <tbody>
      <tr><td class="risk">Mixed values with no discriminator</td><td>Reads cannot reliably choose the correct reveal path.</td><td>Persist provider/version metadata or retain legacy writes until a synchronized cutover.</td></tr>
      <tr><td class="risk">Format heuristic collision</td><td>A prefix, length, or character pattern can change or overlap.</td><td>Use explicit metadata or a sidecar mapping table; treat heuristics as supplementary only.</td></tr>
      <tr><td class="risk">Gateway as single point of failure</td><td>A facade outage can interrupt all token operations.</td><td>Use HA deployment, health checks, limits, tracing, rollback, and direct emergency procedures.</td></tr>
      <tr><td class="risk">Unconverted cold data</td><td>Rarely read records can prolong dependency on the legacy service.</td><td>Schedule proactive batch conversion and track a zero-legacy exit metric.</td></tr>
      <tr><td class="risk">Broken search or joins</td><td>New values may not preserve deterministic lookup or index behavior.</td><td>Classify every query and downstream contract in the compatibility phase; use shadow columns when needed.</td></tr>
      <tr><td class="risk">Plaintext exposure during conversion</td><td>Batch conversion can create sensitive transient states.</td><td>Minimize duration, do not log plaintext, restrict access, encrypt transport, and obtain security approval.</td></tr>
    </tbody>
  </table>

  <h2>6. Daily cutover dashboard</h2>
  <ul>
    <li>legacy values remaining by data domain and table</li>
    <li>target values created by application and policy</li>
    <li>conversion success, failure, retry, and dead-letter counts</li>
    <li>gateway routing and target-service latency</li>
    <li>database batch throughput and lock or replication impact</li>
    <li>authorization failures and audit events</li>
    <li>open incidents and exception owners</li>
  </ul>

  <h2>7. Recommended decision</h2>
  <p><span class="good">Recommended for most production systems:</span> an explicit token-provider discriminator, dual-read behavior, a temporary gateway or shared-service facade where it reduces application changes, controlled batch conversion, and a final reconciliation gate before legacy decommission.</p>
  <p>Use a big bang approach only when an outage is acceptable and the organization has demonstrated full-volume conversion, restore, and rollback capability. Use a shadow column or parallel store when database behavior and downstream dependencies make an in-place mixed state too risky.</p>
</main>
</body>
</html>'''
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    HTML_OUT.write_text(html, encoding="utf-8")


def build_options_html():
    html = r'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Voltage to Thales Token Migration Options</title>
  <style>
    :root { --ink:#172033; --muted:#596579; --navy:#17365d; --blue:#0c4a6e; --soft:#edf5fb; --line:#d7e0ea; --good:#166534; --warn:#9a3412; }
    * { box-sizing:border-box; }
    body { margin:0; color:var(--ink); background:#edf2f7; font:16px/1.58 "Segoe UI", Arial, sans-serif; }
    main { max-width:1120px; min-height:100vh; margin:0 auto; padding:48px 58px 76px; background:#fff; }
    h1,h2,h3 { color:#102a43; line-height:1.2; }
    h1 { font-size:36px; margin:0 0 8px; }
    h2 { font-size:25px; margin:44px 0 14px; padding-bottom:8px; border-bottom:1px solid var(--line); }
    h3 { font-size:18px; margin:24px 0 6px; }
    p { color:var(--muted); margin:0 0 13px; }
    .subtitle { font-size:18px; }
    .toolbar { display:flex; justify-content:flex-end; gap:10px; margin:0 0 20px; }
    button { border:0; border-radius:7px; padding:10px 15px; font-weight:700; background:var(--blue); color:#fff; cursor:pointer; }
    button:hover { background:#17365d; }
    .notice { margin:22px 0; padding:16px 18px; border-left:4px solid var(--blue); background:var(--soft); color:#254057; }
    .grid { display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin:18px 0; }
    .card { border:1px solid var(--line); border-radius:8px; padding:15px; background:#fff; }
    .card strong { display:block; color:var(--blue); margin-bottom:5px; }
    table { width:100%; border-collapse:collapse; margin:16px 0 22px; font-size:14px; }
    th,td { border:1px solid var(--line); padding:10px; vertical-align:top; text-align:left; }
    th { color:#fff; background:var(--navy); }
    tr:nth-child(even) td { background:#f8fbfe; }
    ul,ol { color:var(--muted); padding-left:25px; }
    li { margin:7px 0; }
    .diagram { display:block; width:100%; margin:20px auto 8px; border:1px solid var(--line); border-radius:8px; }
    .caption { margin-top:0; text-align:center; font-size:13px; }
    .option { border-left:5px solid var(--blue); margin:15px 0; padding:4px 0 4px 17px; }
    .option p { margin-bottom:3px; }
    .good { color:var(--good); font-weight:700; }
    .warn { color:var(--warn); font-weight:700; }
    @media (max-width:760px) { main { padding:28px 22px 50px; } h1 { font-size:29px; } .grid { grid-template-columns:1fr; } table { font-size:12px; } }
    @media print { body { background:#fff; } main { max-width:none; padding:0; } .toolbar { display:none; } h2 { break-after:avoid; } table { break-inside:auto; } tr, .option, .diagram { break-inside:avoid; } }
  </style>
</head>
<body>
<main>
  <div class="toolbar"><button type="button" onclick="window.print()">Print / Save as PDF</button></div>
  <h1>Voltage to Thales Token Migration Options</h1>
  <p class="subtitle">Decision guide and implementation planning framework</p>
  <p class="notice"><strong>How to create a PDF:</strong> select <strong>Print / Save as PDF</strong>, then choose <em>Microsoft Print to PDF</em> or <em>Save as PDF</em> in the browser print dialog.</p>

  <h2>Purpose</h2>
  <p>This guide organizes the migration options for moving tokenized or format-preserving protected data from a legacy Voltage implementation to a Thales implementation. It is designed to preserve application availability, prevent uncontrolled mixed-token states, and give application, data, platform, security, and testing teams a shared decision framework.</p>
  <p>It is a planning guide, not a vendor compatibility determination. Token behavior, reversibility, format preservation, determinism, key access, uniqueness, and referential-integrity behavior must be tested for each policy and data domain before production migration.</p>

  <h2>Executive Recommendation</h2>
  <p>For high-availability applications, use a phased migration with explicit token-provider or token-version metadata, a temporary compatibility facade where it reduces application change, and a controlled background conversion process. Keep the legacy reveal capability available until reconciliation proves that legacy-protected records are no longer required.</p>
  <div class="notice"><strong>Primary operating rule:</strong> do not direct new protect requests to the target service while historical legacy values remain in the same logical field unless every stored value can be deterministically routed to the correct reveal service.</div>

  <h2>What This Migration Includes</h2>
  <div class="grid">
    <div class="card"><strong>Policy and behavior</strong>Algorithms, alphabets, lengths, tweaks, keys, determinism, authorization, and format behavior.</div>
    <div class="card"><strong>Application and API contract</strong>Endpoints, request and response schemas, wrappers, dependencies, errors, and caller rollout.</div>
    <div class="card"><strong>Historical data</strong>Stored values, indexes, joins, feeds, archives, batch jobs, and reconciliation.</div>
  </div>

  <h2>Recommended Compatibility Facade Sequence</h2>
  <p>Use this sequence when a shared legacy API contract serves multiple applications and availability requirements make a synchronized conversion risky. A facade reduces the immediate caller change, but it does not remove the need for deterministic data-state routing and controlled historical conversion.</p>
  <img class="diagram" src="assets/compatibility-facade-sequence.png" alt="Five-phase compatibility facade sequence: validate, passthrough, convert, translate, and modernize.">
  <p class="caption">Figure 1. Recommended compatibility facade sequence.</p>

  <h2>How the Gateway Handles Read and Reveal Requests</h2>
  <p>The gateway is an intelligent router, not a blind translator. It accepts a legacy-shaped request, identifies the stored value's provider or version, sends legacy values to the legacy reveal path, and maps Thales values to the Thales request and response contract. Persisted provider/version metadata is the preferred routing input; format-only rules are a fallback only when proven stable and non-overlapping.</p>
  <img class="diagram" src="assets/gateway-read-routing.png" alt="Gateway routing a legacy API request to either the Voltage or Thales reveal path using provider or version metadata.">
  <p class="caption">Figure 2. Read and reveal routing through a compatibility facade.</p>

  <h2>Migration Options at a Glance</h2>
  <img class="diagram" src="assets/migration-options-overview.png" alt="Five migration options, their selection triggers, and principal trade-offs.">
  <p class="caption">Figure 3. Migration option selection overview.</p>

  <section class="option"><h3>1. Compatibility assessment only</h3><p>Compare legacy and target behavior for the policies, data types, and use cases in scope. This can prevent unnecessary work when an interoperable path is proven, but it is not a conversion strategy when protected historical values must change.</p></section>
  <section class="option"><h3>2. Big bang conversion</h3><p>Stop writes during a controlled window, reveal legacy values, protect them with the target service, validate the records, and switch all reads and writes. It creates a clean single-provider end state quickly, but needs a proven full-volume conversion and rollback plan.</p></section>
  <section class="option"><h3>3. Dual read with discriminator</h3><p>Keep both reveal paths active and store a provider/version indicator with each protected value. Move new writes by wave while a background process converts historical records. This minimizes outage but requires disciplined metadata, reconciliation, and a legacy-retirement deadline.</p></section>
  <section class="option"><h3>4. Gateway facade plus dual read</h3><p>Accept the existing legacy API contract through a gateway or compatibility service, initially in passthrough mode. It later normalizes request and response schemas and routes by provider/version, allowing callers to modernize on planned release schedules.</p></section>
  <section class="option"><h3>5. Shadow column or parallel store</h3><p>Maintain legacy and target protected values separately while consumers move in stages. This adds schema work but gives the strongest comparison, rollback, and validation posture when indexes, joins, replication, analytics, or external contracts make in-place mixing risky.</p></section>

  <h2>Write Path Decision</h2>
  <table>
    <thead><tr><th>Condition</th><th>Recommended behavior</th></tr></thead>
    <tbody>
      <tr><td>Provider/version metadata is available</td><td>Move new writes to Thales by application wave and persist the target version with every new value.</td></tr>
      <tr><td>Formats are distinguishable and contract-safe</td><td>Use gateway or shared-service routing, but still prefer durable metadata as the source of truth.</td></tr>
      <tr><td>Formats are indistinguishable or no discriminator can be added</td><td>Keep new writes on the legacy service until historical conversion and the cutover switch can be synchronized.</td></tr>
      <tr><td>Schema change is feasible</td><td>Use a shadow column or mapping table during migration for stronger rollback and reconciliation.</td></tr>
    </tbody>
  </table>

  <h2>Team Responsibilities</h2>
  <table>
    <thead><tr><th>Team</th><th>Primary responsibility</th></tr></thead>
    <tbody>
      <tr><td>Program and architecture</td><td>Decision record, scope, migration waves, exception policy, and acceptance gates.</td></tr>
      <tr><td>Security administrators</td><td>Target policies, keys, access sets, audit configuration, and break-glass controls.</td></tr>
      <tr><td>Application developers</td><td>Facade or shared service, dual-read routing, version persistence, write behavior, and errors.</td></tr>
      <tr><td>DBAs and data engineering</td><td>Tables, indexes, constraints, schema changes, batch windows, backups, and reconciliation queries.</td></tr>
      <tr><td>DevOps and platform</td><td>Gateway/service deployment, secrets, network paths, resilience, observability, scaling, and release automation.</td></tr>
      <tr><td>Testing and operations</td><td>Functional, performance, rollback, and reconciliation evidence; alerts, escalation, cutover support, and legacy shutdown.</td></tr>
    </tbody>
  </table>

  <h2>Minimum Acceptance Evidence</h2>
  <ul>
    <li>Compatibility evidence for each policy, data type, and token behavior.</li>
    <li>A schema or mapping design that shows provider/version persistence and legacy-value identification.</li>
    <li>End-to-end test evidence for protect, reveal, authorization, error handling, legacy reads, and target reads.</li>
    <li>Reconciliation reporting for converted rows, failures, retries, and unresolved exceptions.</li>
    <li>Performance evidence for normal traffic and batch load, including gateway, application, database, and target-service latency.</li>
    <li>Approved rollback, cutover, support, and legacy-decommission plans.</li>
  </ul>

  <h2>Recommended Decision</h2>
  <p><span class="good">Recommended for most production systems:</span> explicit token-provider metadata, dual-read behavior, a temporary facade where it reduces application changes, controlled batch conversion, and a final reconciliation gate before legacy decommission.</p>
  <p><span class="warn">Use big bang conversion only</span> when outage is acceptable and full-volume conversion, restore, and rollback capability have been demonstrated. Use a shadow column or parallel store when database and downstream behavior make an in-place mixed state too risky.</p>
</main>
</body>
</html>'''
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OPTIONS_HTML_OUT.write_text(html, encoding="utf-8")


def build_manager_guide_html():
    """Write the manager guide separately from the operational runbook."""
    html = r'''<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Voltage to Thales Token Migration: Manager Guide</title>
  <style>
    :root { --ink:#172033; --muted:#586579; --navy:#17365d; --blue:#0c4a6e; --soft:#edf5fb; --line:#d7e0ea; --good:#166534; --warn:#9a3412; }
    * { box-sizing:border-box; } body { margin:0; background:#edf2f7; color:var(--ink); font:16px/1.58 "Segoe UI",Arial,sans-serif; }
    main { max-width:1120px; min-height:100vh; margin:auto; padding:46px 58px 76px; background:#fff; } h1,h2,h3 { color:#102a43; line-height:1.2; }
    h1 { margin:0 0 8px; font-size:36px; } h2 { margin:42px 0 13px; padding-bottom:8px; border-bottom:1px solid var(--line); font-size:25px; } h3 { margin:22px 0 6px; font-size:19px; }
    p { margin:0 0 13px; color:var(--muted); } .subtitle { font-size:18px; } .toolbar { display:flex; justify-content:flex-end; margin-bottom:18px; }
    button { border:0; border-radius:7px; padding:10px 15px; background:var(--blue); color:#fff; cursor:pointer; font-weight:700; } button:hover { background:var(--navy); }
    .notice { margin:20px 0; padding:15px 18px; background:var(--soft); border-left:4px solid var(--blue); color:#254057; } .grid { display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin:17px 0; }
    .card { border:1px solid var(--line); border-radius:8px; padding:15px; } .card strong { display:block; color:var(--blue); margin-bottom:4px; } .diagram { display:block; max-width:100%; margin:18px auto 8px; border:1px solid var(--line); border-radius:8px; }
    .caption { font-size:13px; text-align:center; } .option { margin:17px 0; padding:3px 0 5px 17px; border-left:5px solid var(--blue); } table { width:100%; margin:16px 0; border-collapse:collapse; font-size:14px; }
    th,td { padding:10px; border:1px solid var(--line); text-align:left; vertical-align:top; } th { background:var(--navy); color:#fff; } tr:nth-child(even) td { background:#f8fbfe; }
    ul,ol { color:var(--muted); padding-left:25px; } li { margin:7px 0; } .good { color:var(--good); font-weight:700; } .warn { color:var(--warn); font-weight:700; }
    @media(max-width:760px) { main { padding:28px 22px 50px; } h1 { font-size:29px; } .grid { grid-template-columns:1fr; } table { font-size:12px; } }
    @media print { body { background:#fff; } main { max-width:none; padding:0; } .toolbar { display:none; } h2 { break-after:avoid; } .diagram,.option,tr { break-inside:avoid; } }
  </style>
</head>
<body><main>
  <div class="toolbar"><button onclick="window.print()">Print / Save as PDF</button></div>
  <h1>Voltage to Thales Token Migration: Manager Guide</h1>
  <p class="subtitle">Confirm the real scope, choose the right migration pattern, and reduce delivery risk.</p>
  <p class="notice"><strong>Creating a PDF:</strong> select <strong>Print / Save as PDF</strong>, then choose <em>Microsoft Print to PDF</em> or <em>Save as PDF</em> in the browser dialog.</p>

  <h2>Start with the real scope</h2>
  <p>A count of applications that reference an account number, Social Security number, or other sensitive field is not the same as the number of applications that need to change. In a multi-tier application, a browser or mobile screen may only send data to a shared service; the shared service, database layer, event producer, or batch process is usually where data protection is implemented.</p>

  <h2>Three terms used in this guide</h2>
  <div class="grid">
    <div class="card"><strong>Gateway or translation service</strong>A shared API entry point that preserves existing application calls while it routes requests to Voltage or Thales during the transition.</div>
    <div class="card"><strong>Provider/version metadata</strong>A small stored indicator that tells the gateway whether a protected value was created by Voltage or Thales.</div>
    <div class="card"><strong>Historical conversion</strong>A controlled process that reveals a legacy value through Voltage, immediately protects it through Thales, validates it, and records the result.</div>
  </div>

  <h2>Recommended approach for most production systems</h2>
  <p>When continuous availability matters, deploy a gateway or translation service early, record provider/version metadata with each protected value, move new writes to Thales in controlled waves, and convert historical records in the background. Keep the Voltage reveal path until reconciliation proves that legacy values are no longer needed and the rollback period is complete.</p>
  <p class="notice"><strong>Primary operating rule:</strong> do not send new protect requests to Thales while legacy values remain in the same logical field unless the organization can deterministically select the correct reveal service for every value.</p>

  <h2>Program roadmap</h2>
  <div class="grid">
    <div class="card"><strong>1. Confirm scope</strong>Use PQC and PII scans, then validate the actual Voltage owners, sensitive fields, tables, and shared endpoints.</div>
    <div class="card"><strong>2. Choose the pattern</strong>Consider outage tolerance, data volume, schema flexibility, rollback needs, and organizational readiness.</div>
    <div class="card"><strong>3. Prepare the foundation</strong>Stand up the gateway, Thales policies, identities, network paths, monitoring, and necessary schema changes.</div>
    <div class="card"><strong>4. Prove the pilot</strong>Start with a low-risk, well-understood application and validate performance, conversion, and support procedures.</div>
    <div class="card"><strong>5. Convert in waves</strong>Use BDT or an approved utility, reconcile results, and manage records changed during conversion.</div>
    <div class="card"><strong>6. Retire legacy safely</strong>Track legacy inventory, exceptions, inactive systems, and archive paths before removing Voltage connectivity.</div>
  </div>

  <h2>How the transition is staged</h2>
  <p>The gateway or translation service begins by passing existing calls through unchanged. It provides a stable point for authentication, monitoring, and routing while teams convert data and modernize applications at a controlled pace. It is a transition tool; it does not remove the need for database planning or reconciliation.</p>
  <img class="diagram" src="assets/compatibility-facade-sequence.png" alt="Five phase sequence: validate, passthrough, convert, translate, and modernize.">

  <h2>Migration choices: what each one does</h2>
  <p>Compatibility testing is an entry activity that occurs before selecting one of the migration patterns below. It confirms required policy behavior, but it is not itself a data-migration pattern.</p>
  <section class="option"><h3>1. Big bang conversion</h3><p>Pause updates during a planned window, convert and validate all legacy values, then resume with Thales as the only provider. It reaches a clean end state quickly but needs an approved outage, tested capacity, and credible row-level rollback.</p></section>
  <img class="diagram" src="assets/big-bang-conversion-flow.png" alt="Big bang conversion flow from Voltage to Thales in a planned cutover window.">
  <p><strong>Resilience option:</strong> when storage permits, retain an unchanged Voltage table or database copy and write transformed values to a separate Thales table. During the write freeze, rollback can be as simple as keeping the gateway on the Voltage copy. Once new Thales writes are accepted, the Voltage copy is stale; later rollback needs change replay, dual-write, reverse conversion, or another controlled outage.</p>
  <section class="option"><h3>2. Dual read with provider/version metadata</h3><p>Voltage and Thales values coexist temporarily. The stored provider/version tells the gateway how to route each reveal request. New writes move to Thales in waves while a background process converts historical values. This is typically the lowest-outage option but requires disciplined metadata and reconciliation.</p></section>
  <img class="diagram" src="assets/dual-read-migration-flow.png" alt="Dual-read flow routes each value to Voltage or Thales based on provider/version metadata.">
  <p><strong>Rollback posture:</strong> stop new Thales writes and keep the gateway routing each existing record by its trusted provider/version metadata. This preserves readability without changing the stored values. A return to Voltage-only requires reconversion or a restored and replayed data set.</p>
  <section class="option"><h3>Where the routing logic lives</h3><p>A gateway is not a separate migration pattern. It is one place to implement the routing needed by a dual-read or shadow design. The same logic can live in a shared application service or data-access layer when an enterprise API gateway is not appropriate. A big bang conversion can use a gateway for the final switch, but does not require one if applications can change configuration or a shared wrapper directly.</p></section>
  <section class="option"><h3>3. Shadow column or parallel store</h3><p>Keep old and new protected values separately while the organization validates query behavior, replication, analytics, and external contracts. It adds database and consumer work but provides the strongest comparison and rollback position.</p></section>
  <img class="diagram" src="assets/shadow-store-migration-flow.png" alt="Shadow column or parallel store keeps Voltage and Thales values separately during validation.">
  <p><strong>Rollback posture:</strong> retain both values and direct the gateway back to the Voltage value for records where it remains current. If Thales-only writes have begun, a replay, dual-write, or reverse-conversion plan is still required before the old value can again be treated as authoritative.</p>

  <h2>Pros and cons matrix</h2>
  <table><thead><tr><th>Migration pattern</th><th>Pros</th><th>Cons and controls</th><th>Routing requirement</th></tr></thead><tbody>
    <tr><td><strong>Big bang conversion</strong></td><td>Simple end state with one provider; no provider/version routing column is required; can be easy to roll back during a write freeze when an unchanged Voltage table or backup copy is retained; can use normal release controls, rehearsal, and pre-cutover validation.</td><td>Requires an approved outage or write freeze; full-volume conversion, validation, and restore must complete in the window; a strong rollback design needs an original copy/backup; after Thales writes begin, the old copy is stale without delta replay or reverse conversion.</td><td>No gateway is required. Applications can switch endpoint/configuration or use a shared wrapper. A gateway can still simplify the final switch and observability.</td></tr>
    <tr><td><strong>Dual read with provider/version metadata</strong></td><td>No planned outage is normally required; values can migrate by application wave; no separate full copy of the original table is required; rollback preserves readability because each value remains routed by its trusted provider/version; supports gradual testing and operational learning.</td><td>Requires schema or external-metadata changes; requires routing logic and two reveal paths during transition; requires reconciliation, a delta plan, and a deadline for old values; metadata must be protected from incorrect updates.</td><td>A routing layer is required, but it can be an API gateway, shared service, or data-access component. It does not have to be a separate gateway product.</td></tr>
    <tr><td><strong>Shadow column or parallel store</strong></td><td>No planned outage is normally required; keeps Voltage and Thales values separate for comparison; avoids mixed values in one field; provides strong rollback while both values remain current; useful for sensitive indexes, joins, replication, analytics, and partners.</td><td>Requires schema or parallel-store work; may require dual writes or change capture; increases storage and data-governance scope; every consumer needs a clear authoritative-value rule; cleanup is required after the transition.</td><td>A routing or authoritative-value selection rule is required. It can live in a gateway, shared service, or application/data-access layer.</td></tr>
  </tbody></table>

  <h2>Decision factors</h2>
  <table><thead><tr><th>Question</th><th>Why it changes the decision</th></tr></thead><tbody>
    <tr><td>Can business accept a planned outage?</td><td>If yes, a big bang conversion may be viable. If no, use a staged pattern.</td></tr>
    <tr><td>Can the database store a provider/version flag or a second protected value?</td><td>If yes, safe coexistence, routing, reconciliation, and rollback become much easier.</td></tr>
    <tr><td>Are indexes, joins, searches, reports, or partners sensitive to the protected format?</td><td>These dependencies increase the value of a shadow column/parallel-store approach and deeper testing.</td></tr>
    <tr><td>How many applications use a common legacy API or wrapper?</td><td>A gateway can reduce immediate application work when it becomes the shared integration point.</td></tr>
    <tr><td>How mature are documentation, testing, ownership, and operations?</td><td>Lower readiness favors a smaller pilot, additional staff augmentation, and more conservative rollout waves.</td></tr>
  </tbody></table>

  <h2>Leadership checkpoints</h2>
  <ul><li>Approve the validated application and data scope before estimating the program.</li><li>Approve the migration pattern and database metadata strategy before production code changes.</li><li>Fund a representative pilot before committing to large-scale waves.</li><li>Require evidence for data reconciliation, performance, rollback, support handover, and legacy retirement.</li></ul>
  <p><span class="good">Recommended default:</span> gateway-led, dual-read migration with explicit provider/version metadata and controlled batch conversion. <span class="warn">Use big bang conversion only</span> when full-volume conversion, restore, rollback, and the outage window have been demonstrated.</p>
</main></body></html>'''
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    OPTIONS_HTML_OUT.write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build_docx()
    build_html()
    build_options_html()
    build_manager_guide_html()
    print(DOCX_OUT)
    print(HTML_OUT)
    print(OPTIONS_HTML_OUT)
