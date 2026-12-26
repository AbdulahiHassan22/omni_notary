import hashlib
import io
import re
from html import unescape
from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.documents.models import Document, DocumentVersion, Template


def compute_sha256(file_obj) -> str:
    hasher = hashlib.sha256()
    if hasattr(file_obj, "chunks"):
        for chunk in file_obj.chunks():
            hasher.update(chunk)
        file_obj.seek(0)
    elif isinstance(file_obj, (bytes, bytearray)):
        hasher.update(file_obj)
    else:
        pos = file_obj.tell()
        file_obj.seek(0)
        while True:
            data = file_obj.read(65536)
            if not data:
                break
            hasher.update(data)
        file_obj.seek(pos)
    return hasher.hexdigest()


def render_html_placeholders(body_html: str, context: dict) -> str:
    def replacer(match):
        key = match.group(1).strip()
        return str(context.get(key, f"[{key}]"))

    return re.sub(r"\{\{\s*([a-zA-Z0-9_]+)\s*\}\}", replacer, body_html)


def _strip_tags_to_paragraphs(html_text: str):
    cleaned = re.sub(r"<\s*br\s*/?\s*>", "\n", html_text, flags=re.I)
    cleaned = re.sub(r"</\s*(p|div|h1|h2|h3|h4|li|tr)\s*>", "\n\n", cleaned, flags=re.I)
    cleaned = re.sub(r"<[^>]+>", "", cleaned)
    cleaned = unescape(cleaned)
    return [p.strip() for p in cleaned.split("\n\n") if p.strip()]


def build_branded_pdf_bytes(*, title: str, tenant_name: str, body_html: str, metadata: dict = None) -> bytes:
    """
    Generates a crisp OmniTeckno / OmniNotary branded PDF using ReportLab.
    """
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=letter,
        rightMargin=0.75 * inch,
        leftMargin=0.75 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title=title,
    )
    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0F172A")
    blue = colors.HexColor("#2563EB")
    slate = colors.HexColor("#334155")
    amber_bg = colors.HexColor("#FEF3C7")
    amber_border = colors.HexColor("#F59E0B")
    amber_text = colors.HexColor("#92400E")

    header_style = ParagraphStyle(
        "OmniHeader", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=13, textColor=colors.white
    )
    sub_style = ParagraphStyle(
        "OmniSub", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#CBD5E1")
    )
    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Heading1"], fontName="Helvetica-Bold", fontSize=18, textColor=navy, spaceAfter=6
    )
    body_style = ParagraphStyle(
        "DocBody", parent=styles["Normal"], fontName="Helvetica", fontSize=10.5, textColor=slate, leading=16, spaceAfter=8
    )
    banner_style = ParagraphStyle(
        "Banner", parent=styles["Normal"], fontName="Helvetica-Bold", fontSize=7.5, textColor=amber_text, alignment=1
    )
    meta_style = ParagraphStyle(
        "Meta", parent=styles["Normal"], fontName="Helvetica", fontSize=8.5, textColor=colors.HexColor("#64748B")
    )

    story = []

    # Top OmniTeckno Navy Header Bar
    header_table = Table(
        [[Paragraph("OMNITECKNO  |  OMNINOTARY & LEGAL SERVICES", header_style), Paragraph(tenant_name, sub_style)]],
        colWidths=[4.8 * inch, 2.2 * inch],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), navy),
                ("LEFTPADDING", (0, 0), (-1, -1), 14),
                ("RIGHTPADDING", (0, 0), (-1, -1), 14),
                ("TOPPADDING", (0, 0), (-1, -1), 12),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]
        )
    )
    story.append(header_table)

    # Compliance banner
    banner_table = Table([[Paragraph(settings.PROTOTYPE_NOTICE, banner_style)]], colWidths=[7.0 * inch])
    banner_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), amber_bg),
                ("BOX", (0, 0), (-1, -1), 0.75, amber_border),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(banner_table)
    story.append(Spacer(1, 18))

    # Document Title
    story.append(Paragraph(title, title_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=blue, spaceAfter=14))

    # Body Paragraphs
    for para in _strip_tags_to_paragraphs(body_html):
        safe_para = para.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>")
        story.append(Paragraph(safe_para, body_style))

    story.append(Spacer(1, 24))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#CBD5E1"), spaceAfter=8))

    meta_lines = [
        f"Generated by OmniNotary & Legal Services (OMNIOS LLC) on {timezone.now().strftime('%Y-%m-%d %H:%M UTC')}",
        f"Tenant Organization: {tenant_name}",
    ]
    if metadata:
        for k, v in metadata.items():
            meta_lines.append(f"{k}: {v}")
    for line in meta_lines:
        story.append(Paragraph(line, meta_style))

    doc.build(story)
    return buf.getvalue()


@transaction.atomic
def generate_document_from_template(
    *, template: Template, context: dict, title: str, actor, client=None, matter=None, appointment=None
):
    rendered_html = render_html_placeholders(template.body_html, context)
    pdf_bytes = build_branded_pdf_bytes(
        title=title,
        tenant_name=template.tenant.name,
        body_html=rendered_html,
        metadata={"Template": template.name, "Category": template.category, "Generated By": actor.full_name},
    )
    checksum = compute_sha256(pdf_bytes)
    safe_filename = re.sub(r"[^a-zA-Z0-9_-]+", "_", title).strip("_")[:60] or "document"
    filename = f"{safe_filename}_v1.pdf"

    document = Document.objects.create(
        tenant=template.tenant,
        title=title,
        category=Document.Category.NOTARY if template.category == Template.Category.NOTARY else Document.Category.LEGAL,
        client=client,
        matter=matter,
        appointment=appointment,
        tags=["generated", template.category.lower()],
        uploaded_by=actor,
    )
    version = DocumentVersion.objects.create(
        tenant=template.tenant,
        document=document,
        version_number=1,
        file=ContentFile(pdf_bytes, name=filename),
        original_filename=filename,
        content_type="application/pdf",
        file_size=len(pdf_bytes),
        checksum_sha256=checksum,
        created_by=actor,
        change_note=f"Generated from template '{template.name}'",
    )
    return document, version
