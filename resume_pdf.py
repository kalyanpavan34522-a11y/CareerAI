from io import BytesIO
import os
import textwrap
from xml.sax.saxutils import escape

from PIL import Image as PILImage, ImageDraw, ImageOps
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Image as RLImage,
    KeepTogether,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from pypdf import PdfReader, PdfWriter

VALID_TEMPLATES = {"classic", "modern", "ats", "minimal"}

# Mandatory white background + readable dark text + subtle CareerAI purple/grey accents
COLOR_WHITE = colors.HexColor("#FFFFFF")
COLOR_BLACK = colors.HexColor("#111827")
COLOR_DARK_GREY = colors.HexColor("#374151")
COLOR_MUTED = colors.HexColor("#4B5563")
COLOR_DIVIDER = colors.HexColor("#D1D5DB")
COLOR_LIGHT_BORDER = colors.HexColor("#E5E7EB")
COLOR_ACCENT = colors.HexColor("#5B3CC4")
COLOR_ACCENT_SOFT = colors.HexColor("#7C5CE6")

# Keep certificate appending bounded for predictable memory use on web servers.
MAX_CERTIFICATE_FILES = 10
MAX_CERTIFICATE_TOTAL_BYTES = 20 * 1024 * 1024
MAX_CERTIFICATE_PAGES_PER_PDF = 40
MAX_CERTIFICATE_TOTAL_PAGES = 100


class CertificateAttachmentError(ValueError):
    """Raised when an uploaded certificate cannot safely be appended to a resume."""


def _certificate_image_to_pdf(image_bytes, filename):
    """Convert one validated certificate image into a clean, A4 PDF page."""
    try:
        with PILImage.open(BytesIO(image_bytes)) as source:
            image = ImageOps.exif_transpose(source)
            # Use the first frame for animated/multi-frame formats if encountered.
            if getattr(image, "is_animated", False):
                image.seek(0)
            image.load()
            if image.mode in ("RGBA", "LA") or "transparency" in image.info:
                rgba = image.convert("RGBA")
                white = PILImage.new("RGB", rgba.size, "white")
                white.paste(rgba, mask=rgba.getchannel("A"))
                image = white
            else:
                image = image.convert("RGB")

            page_w, page_h = A4
            margin = 15 * mm
            header_h = 18 * mm
            available_w = page_w - 2 * margin
            available_h = page_h - 2 * margin - header_h
            img_w, img_h = image.size
            scale = min(available_w / img_w, available_h / img_h)
            draw_w, draw_h = img_w * scale, img_h * scale
            x = (page_w - draw_w) / 2
            y = margin + (available_h - draw_h) / 2

            output = BytesIO()
            pdf = canvas.Canvas(output, pagesize=A4, pageCompression=1)
            pdf.setTitle(f"Certificate - {os.path.basename(filename or 'Uploaded certificate')}")
            pdf.setFillColor(COLOR_ACCENT)
            pdf.setFont("Helvetica-Bold", 12)
            label = os.path.basename(filename or "Uploaded certificate")
            # Keep the heading within the printable width.
            label = label if len(label) <= 85 else label[:82] + "..."
            pdf.drawString(margin, page_h - margin - 4 * mm, label)
            pdf.setStrokeColor(COLOR_LIGHT_BORDER)
            pdf.setLineWidth(0.6)
            pdf.line(margin, page_h - margin - 8 * mm, page_w - margin, page_h - margin - 8 * mm)
            pdf.drawImage(
                ImageReader(image),
                x,
                y,
                width=draw_w,
                height=draw_h,
                preserveAspectRatio=True,
                mask="auto",
            )
            pdf.showPage()
            pdf.save()
            return output.getvalue()
    except CertificateAttachmentError:
        raise
    except Exception as exc:
        raise CertificateAttachmentError(
            f"The uploaded certificate image '{os.path.basename(filename or 'document')}' could not be added to the PDF. Please upload it again as JPG or PNG."
        ) from exc


def _certificate_index_to_pdf(attachments):
    """Create an index page that clearly separates the resume from attachments."""
    output = BytesIO()
    page_w, page_h = A4
    margin = 18 * mm
    pdf = canvas.Canvas(output, pagesize=A4, pageCompression=1)
    pdf.setTitle("CareerAI Certificate Attachments")

    def start_page():
        pdf.setFillColor(COLOR_ACCENT)
        pdf.setFont("Helvetica-Bold", 19)
        pdf.drawString(margin, page_h - margin, "Certificate Attachments")
        pdf.setFillColor(COLOR_MUTED)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(margin, page_h - margin - 17, "The following original documents are attached after the resume.")
        pdf.setStrokeColor(COLOR_DIVIDER)
        pdf.line(margin, page_h - margin - 25, page_w - margin, page_h - margin - 25)
        return page_h - margin - 48

    y = start_page()
    for index, item in enumerate(attachments, start=1):
        name = os.path.basename(str(item.get("filename") or f"Certificate {index}"))
        wrapped = textwrap.wrap(name, width=76) or [name]
        required_h = max(17, len(wrapped) * 13 + 5)
        if y - required_h < margin:
            pdf.showPage()
            y = start_page()
        pdf.setFillColor(COLOR_BLACK)
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(margin, y, f"{index}.")
        pdf.setFont("Helvetica", 10)
        for line_no, line in enumerate(wrapped):
            pdf.drawString(margin + 20, y - line_no * 13, line)
        y -= required_h

    pdf.save()
    return output.getvalue()


def append_certificate_documents(resume_pdf_bytes, attachments):
    """Append owned certificate PDFs and images after the generated resume.

    Each attachment must provide ``filename``, ``mime_type`` and ``bytes``.
    PDF pages retain their original page sizes; JPG/PNG images are placed on A4
    pages without stretching. The caller is responsible for checking ownership
    of each file before passing its bytes here.
    """
    attachments = attachments if isinstance(attachments, list) else []
    if not attachments:
        return resume_pdf_bytes
    if len(attachments) > MAX_CERTIFICATE_FILES:
        raise CertificateAttachmentError(
            f"A resume can include up to {MAX_CERTIFICATE_FILES} uploaded certificate files. Remove extra files and try again."
        )

    total_bytes = 0
    prepared = []
    total_pages = 0
    for item in attachments:
        raw_bytes = item.get("bytes") if isinstance(item, dict) else None
        if not isinstance(raw_bytes, (bytes, bytearray)) or not raw_bytes:
            continue
        raw_bytes = bytes(raw_bytes)
        total_bytes += len(raw_bytes)
        if total_bytes > MAX_CERTIFICATE_TOTAL_BYTES:
            raise CertificateAttachmentError(
                "The combined certificate attachments exceed 20 MB. Reduce the file sizes and try again."
            )

        filename = os.path.basename(str(item.get("filename") or "certificate"))
        mime_type = str(item.get("mime_type") or "").lower()
        extension = os.path.splitext(filename)[1].lower()

        if mime_type == "application/pdf" or extension == ".pdf":
            try:
                reader = PdfReader(BytesIO(raw_bytes), strict=False)
                if reader.is_encrypted:
                    raise CertificateAttachmentError(
                        f"The certificate '{filename}' is password-protected. Upload an unlocked PDF."
                    )
                page_count = len(reader.pages)
                if page_count < 1:
                    raise CertificateAttachmentError(f"The certificate '{filename}' has no pages.")
                if page_count > MAX_CERTIFICATE_PAGES_PER_PDF:
                    raise CertificateAttachmentError(
                        f"The certificate '{filename}' has more than {MAX_CERTIFICATE_PAGES_PER_PDF} pages. Please upload a shorter PDF."
                    )
                prepared.append(("pdf", reader, filename))
                total_pages += page_count
            except CertificateAttachmentError:
                raise
            except Exception as exc:
                raise CertificateAttachmentError(
                    f"The uploaded certificate '{filename}' is not a readable PDF. Please upload it again."
                ) from exc
        elif mime_type in ("image/jpeg", "image/png") or extension in (".jpg", ".jpeg", ".png"):
            image_pdf = _certificate_image_to_pdf(raw_bytes, filename)
            prepared.append(("pdf", PdfReader(BytesIO(image_pdf), strict=False), filename))
            total_pages += 1
        else:
            raise CertificateAttachmentError(
                f"The certificate '{filename}' has an unsupported format. Use PDF, JPG or PNG."
            )

        if total_pages > MAX_CERTIFICATE_TOTAL_PAGES:
            raise CertificateAttachmentError(
                f"The certificate attachments exceed {MAX_CERTIFICATE_TOTAL_PAGES} pages in total. Reduce the documents and try again."
            )

    if not prepared:
        return resume_pdf_bytes

    try:
        writer = PdfWriter()
        writer.append(PdfReader(BytesIO(resume_pdf_bytes), strict=False))
        index_reader = PdfReader(BytesIO(_certificate_index_to_pdf([
            {"filename": item[2]} for item in prepared
        ])), strict=False)
        for page in index_reader.pages:
            writer.add_page(page)

        for _kind, reader, _filename in prepared:
            for source_page in reader.pages:
                # Uploaded certificates are documents, not interactive forms;
                # discard annotations to avoid carrying active links/widgets.
                if "/Annots" in source_page:
                    del source_page["/Annots"]
                writer.add_page(source_page)

        output = BytesIO()
        writer.write(output)
        return output.getvalue()
    except CertificateAttachmentError:
        raise
    except Exception as exc:
        raise CertificateAttachmentError(
            "CareerAI could not combine the certificate attachments with the resume. Please try downloading again or re-upload the certificate."
        ) from exc


def _esc(text):
    if text is None:
        return ""
    return escape(str(text).strip())


def _safe_str(val):
    if val is None:
        return ""
    return str(val).strip()


def _non_empty_list(items):
    if not isinstance(items, list):
        return []
    return [item for item in items if item]


def _flatten_tech_skills(tech):
    if not isinstance(tech, dict):
        return []
    groups = [
        ("Programming Languages", tech.get("programming_languages") or [], tech.get("programming_other")),
        ("Web Technologies", tech.get("web_technologies") or [], tech.get("web_other")),
        ("Database Technologies", tech.get("database_technologies") or [], tech.get("database_other")),
        ("Developer Tools", tech.get("developer_tools") or [], tech.get("tools_other")),
        ("Other Technical Skills", tech.get("other_skills") or [], tech.get("other_custom")),
    ]
    result = []
    for label, selected, custom in groups:
        items = [_safe_str(x) for x in (selected if isinstance(selected, list) else []) if _safe_str(x)]
        if isinstance(custom, list):
            items.extend([_safe_str(x) for x in custom if _safe_str(x)])
        elif isinstance(custom, str) and custom.strip():
            items.extend([s.strip() for s in custom.split(",") if s.strip()])
        # Deduplicate preserving order
        seen = set()
        deduped = []
        for it in items:
            low = it.lower()
            if low not in seen:
                seen.add(low)
                deduped.append(it)
        if deduped:
            result.append((label, deduped))
    return result


def _flatten_soft_skills(soft):
    if not isinstance(soft, dict):
        return []
    items = [_safe_str(x) for x in (soft.get("selected") or []) if _safe_str(x)]
    custom = soft.get("custom")
    if isinstance(custom, list):
        items.extend([_safe_str(x) for x in custom if _safe_str(x)])
    elif isinstance(custom, str) and custom.strip():
        items.extend([s.strip() for s in custom.split(",") if s.strip()])
    seen = set()
    out = []
    for it in items:
        if it.lower() not in seen:
            seen.add(it.lower())
            out.append(it)
    return out


def _flatten_hobbies(hobbies):
    if not isinstance(hobbies, dict):
        return []
    groups = [
        ("Technical Interests", hobbies.get("technical") or []),
        ("Creative Interests", hobbies.get("creative") or []),
        ("Personal Interests", hobbies.get("personal") or []),
        ("Other Interests", hobbies.get("custom") or []),
    ]
    out = []
    for label, raw in groups:
        vals = [_safe_str(x) for x in (raw if isinstance(raw, list) else []) if _safe_str(x)]
        if vals:
            out.append((label, vals))
    return out


def _make_circular_photo_bytes(photo_bytes, output_size=600):
    """Center-crop a profile photo to a square and apply a transparent circular mask."""
    if not photo_bytes:
        return None
    try:
        with PILImage.open(BytesIO(photo_bytes)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
        width, height = image.size
        if width <= 0 or height <= 0:
            return None

        # Favor the upper-middle portion of portrait photos so the face remains in frame.
        square = ImageOps.fit(
            image,
            (output_size, output_size),
            method=PILImage.Resampling.LANCZOS,
            centering=(0.5, 0.34),
        ).convert("RGBA")
        mask = PILImage.new("L", (output_size, output_size), 0)
        ImageDraw.Draw(mask).ellipse((2, 2, output_size - 3, output_size - 3), fill=255)
        square.putalpha(mask)
        ImageDraw.Draw(square).ellipse(
            (3, 3, output_size - 4, output_size - 4),
            outline=(209, 213, 219, 255),
            width=max(2, output_size // 150),
        )
        output = BytesIO()
        square.save(output, format="PNG", optimize=True)
        return output.getvalue()
    except Exception:
        return None


def _build_photo_flowable(photo_bytes, size_mm=27):
    """Build a square, circularly-masked photo for the PDF header."""
    circular_bytes = _make_circular_photo_bytes(photo_bytes)
    if not circular_bytes:
        return None
    try:
        buf = BytesIO(circular_bytes)
        rl_img = RLImage(buf, width=size_mm * mm, height=size_mm * mm, mask="auto")
        rl_img.hAlign = "RIGHT"
        return rl_img
    except Exception:
        return None


def _format_date_of_birth(value):
    """Format an HTML date input value as DD/MM/YYYY for the resume."""
    raw = _safe_str(value)
    if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
        year, month, day = raw.split("-")
        if year.isdigit() and month.isdigit() and day.isdigit():
            return f"{day}/{month}/{year}"
    return raw


def _draw_white_page(canvas, doc):
    """Explicitly paint every A4 page pure white so dark mode or viewers never darken it."""
    canvas.saveState()
    canvas.setFillColor(COLOR_WHITE)
    canvas.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
    canvas.restoreState()


def _make_styles(template):
    if template == "classic":
        name_font = "Times-Bold"
        head_font = "Times-Bold"
        body_font = "Helvetica"
        bold_font = "Helvetica-Bold"
        accent = COLOR_ACCENT
        name_align = TA_LEFT
    elif template == "modern":
        name_font = "Helvetica-Bold"
        head_font = "Helvetica-Bold"
        body_font = "Helvetica"
        bold_font = "Helvetica-Bold"
        accent = COLOR_ACCENT
        name_align = TA_LEFT
    elif template == "ats":
        name_font = "Helvetica-Bold"
        head_font = "Helvetica-Bold"
        body_font = "Helvetica"
        bold_font = "Helvetica-Bold"
        accent = COLOR_BLACK
        name_align = TA_LEFT
    else:  # minimal
        name_font = "Helvetica-Bold"
        head_font = "Helvetica-Bold"
        body_font = "Helvetica"
        bold_font = "Helvetica-Bold"
        accent = COLOR_ACCENT_SOFT
        name_align = TA_LEFT

    return {
        "name": ParagraphStyle(
            "ResumeName",
            fontName=name_font,
            fontSize=20 if template != "ats" else 18,
            leading=24,
            textColor=COLOR_BLACK,
            alignment=name_align,
            spaceAfter=2,
        ),
        "title": ParagraphStyle(
            "ResumeTitle",
            fontName=bold_font if template == "modern" else body_font,
            fontSize=11,
            leading=14,
            textColor=accent if template != "ats" else COLOR_DARK_GREY,
            alignment=name_align,
            spaceAfter=4,
        ),
        "contact": ParagraphStyle(
            "ResumeContact",
            fontName=body_font,
            fontSize=9.2,
            leading=13,
            textColor=COLOR_DARK_GREY,
            wordWrap="CJK",
        ),
        "section_heading": ParagraphStyle(
            "SectionHeading",
            fontName=head_font,
            fontSize=11,
            leading=14,
            textColor=accent if template != "ats" else COLOR_BLACK,
            spaceBefore=8,
            spaceAfter=3,
            keepWithNext=True,
        ),
        "entry_title": ParagraphStyle(
            "EntryTitle",
            fontName=bold_font,
            fontSize=10,
            leading=13.5,
            textColor=COLOR_BLACK,
            spaceAfter=1,
        ),
        "entry_sub": ParagraphStyle(
            "EntrySub",
            fontName=body_font,
            fontSize=9.3,
            leading=12.5,
            textColor=COLOR_MUTED,
            spaceAfter=2,
            wordWrap="CJK",
        ),
        "body": ParagraphStyle(
            "BodyText",
            fontName=body_font,
            fontSize=9.5,
            leading=13.5,
            textColor=COLOR_DARK_GREY,
            spaceAfter=3,
            wordWrap="CJK",
        ),
        "bullet": ParagraphStyle(
            "BulletText",
            fontName=body_font,
            fontSize=9.3,
            leading=13,
            textColor=COLOR_DARK_GREY,
            leftIndent=10,
            firstLineIndent=-7,
            spaceAfter=2,
            wordWrap="CJK",
        ),
        "meta_right": ParagraphStyle(
            "MetaRight",
            fontName=body_font,
            fontSize=9,
            leading=12.5,
            textColor=COLOR_MUTED,
            alignment=TA_RIGHT,
        ),
    }


def _add_section_header(story, title, styles, template):
    story.append(Spacer(1, 3))
    story.append(Paragraph(_esc(title.upper()), styles["section_heading"]))
    line_color = COLOR_ACCENT if template == "modern" else (COLOR_BLACK if template == "ats" else COLOR_DIVIDER)
    thickness = 1.1 if template == "modern" else (0.9 if template == "ats" else 0.7)
    hr = HRFlowable(width="100%", thickness=thickness, color=line_color, spaceBefore=0, spaceAfter=5)
    hr.keepWithNext = True
    story.append(hr)


def _lines_to_bullets(text, styles):
    out = []
    lines = [ln.strip().lstrip("•-*").strip() for ln in _safe_str(text).splitlines() if ln.strip()]
    for ln in lines:
        out.append(Paragraph(f"• {_esc(ln)}", styles["bullet"]))
    return out


def generate_resume_pdf(resume_data, template="classic", photo_bytes=None):
    """
    Generate an exact A4 portrait PDF with a pure white (#FFFFFF) background and selectable text.
    Returns bytes of the generated PDF.
    """
    template = (template or "classic").strip().lower()
    if template not in VALID_TEMPLATES:
        template = "classic"

    data = resume_data if isinstance(resume_data, dict) else {}
    visibility = data.get("section_visibility") or {}
    show_experience = visibility.get("experience", True)
    show_personal_details = visibility.get("personal_details", True)
    show_declaration = visibility.get("declaration", True)

    margin_mm = 13
    page_w, page_h = A4
    content_w = page_w - 2 * (margin_mm * mm)

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=margin_mm * mm,
        rightMargin=margin_mm * mm,
        topMargin=margin_mm * mm,
        bottomMargin=margin_mm * mm,
        title="CareerAI Resume",
    )

    styles = _make_styles(template)
    story = []

    # 1. Personal Info & Contact Header
    pi = data.get("personal_info") or {}
    full_name = _safe_str(pi.get("full_name")) or "Student Resume"
    job_title = _safe_str(pi.get("job_title"))
    phone = _safe_str(pi.get("phone"))
    email = _safe_str(pi.get("email"))
    location_parts = [p for p in [_safe_str(pi.get("city")), _safe_str(pi.get("state")), _safe_str(pi.get("country"))] if p]
    location_str = ", ".join(location_parts)

    contact_parts = []
    if phone:
        contact_parts.append(f"Phone: {_esc(phone)}")
    if email:
        contact_parts.append(f"Email: {_esc(email)}")
    if location_str:
        contact_parts.append(f"Location: {_esc(location_str)}")

    link_parts = []
    if _safe_str(pi.get("linkedin_url")):
        link_parts.append(f"LinkedIn: {_esc(pi.get('linkedin_url'))}")
    if _safe_str(pi.get("github_url")):
        link_parts.append(f"GitHub: {_esc(pi.get('github_url'))}")
    if _safe_str(pi.get("portfolio_url")):
        link_parts.append(f"Portfolio: {_esc(pi.get('portfolio_url'))}")

    header_left = [Paragraph(_esc(full_name), styles["name"])]
    if job_title:
        header_left.append(Paragraph(_esc(job_title), styles["title"]))
    if contact_parts:
        header_left.append(Paragraph("  |  ".join(contact_parts), styles["contact"]))
    if link_parts:
        header_left.append(Paragraph("  |  ".join(link_parts), styles["contact"]))

    # ATS-Friendly omits photo to ensure clean ATS parsing; Classic, Modern, Minimal display photo cleanly
    photo_flowable = None if template == "ats" else _build_photo_flowable(photo_bytes)

    if photo_flowable:
        photo_col_w = 29 * mm
        header_table = Table(
            [[header_left, photo_flowable]],
            colWidths=[content_w - photo_col_w, photo_col_w],
        )
        header_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), COLOR_WHITE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        if template == "modern":
            header_table.setStyle(
                TableStyle(
                    [
                        ("LINEBEFORE", (0, 0), (0, 0), 3, COLOR_ACCENT),
                        ("LEFTPADDING", (0, 0), (0, 0), 8),
                    ]
                )
            )
        story.append(header_table)
    else:
        if template == "modern":
            modern_box = Table([[header_left]], colWidths=[content_w])
            modern_box.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), COLOR_WHITE),
                        ("LINEBEFORE", (0, 0), (0, 0), 3, COLOR_ACCENT),
                        ("LEFTPADDING", (0, 0), (0, 0), 8),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 0),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                    ]
                )
            )
            story.append(modern_box)
        else:
            story.extend(header_left)

    story.append(
        HRFlowable(
            width="100%",
            thickness=1.2 if template in ("classic", "modern") else 0.8,
            color=COLOR_ACCENT if template == "modern" else COLOR_DIVIDER,
            spaceBefore=4,
            spaceAfter=4,
        )
    )

    # 2. Career Objective
    objective = _safe_str(data.get("career_objective"))
    if objective:
        _add_section_header(story, "Career Objective", styles, template)
        story.append(Paragraph(_esc(objective).replace("\n", "<br/>"), styles["body"]))

    # 3. Professional Summary
    summary = _safe_str(data.get("professional_summary"))
    if summary:
        _add_section_header(story, "Professional Summary", styles, template)
        story.append(Paragraph(_esc(summary).replace("\n", "<br/>"), styles["body"]))

    # 4. Educational Qualifications
    education_entries = [
        e
        for e in _non_empty_list(data.get("education"))
        if isinstance(e, dict)
        and any(_safe_str(e.get(k)) for k in ("qualification", "institution", "board_university", "specialization", "score", "year_of_passing", "expected_graduation_year", "year_of_study", "category"))
    ]
    if education_entries:
        _add_section_header(story, "Educational Qualifications", styles, template)
        for edu in education_entries:
            title_bits = [b for b in [_safe_str(edu.get("qualification")) or _safe_str(edu.get("category")), _safe_str(edu.get("specialization"))] if b]
            left_title = " — ".join(title_bits) if title_bits else "Academic Qualification"
            year_bits = []
            if _safe_str(edu.get("year_of_study")):
                year_bits.append(f"Year: {_safe_str(edu.get('year_of_study'))}")
            if _safe_str(edu.get("year_of_passing")):
                year_bits.append(f"Passed: {_safe_str(edu.get('year_of_passing'))}")
            elif _safe_str(edu.get("expected_graduation_year")):
                year_bits.append(f"Expected: {_safe_str(edu.get('expected_graduation_year'))}")
            right_meta = " | ".join(year_bits)

            row_tbl = Table(
                [[Paragraph(_esc(left_title), styles["entry_title"]), Paragraph(_esc(right_meta), styles["meta_right"])]],
                colWidths=[content_w * 0.68, content_w * 0.32],
            )
            row_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), COLOR_WHITE),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 1),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ]
                )
            )

            entry_flow = [row_tbl]
            sub_bits = []
            if _safe_str(edu.get("institution")):
                sub_bits.append(_safe_str(edu.get("institution")))
            if _safe_str(edu.get("board_university")):
                sub_bits.append(_safe_str(edu.get("board_university")))
            if _safe_str(edu.get("score")):
                sub_bits.append(f"CGPA / Percentage: {_safe_str(edu.get('score'))}")
            if sub_bits:
                entry_flow.append(Paragraph(_esc("  |  ".join(sub_bits)), styles["entry_sub"]))
            entry_flow.append(Spacer(1, 3))
            story.append(KeepTogether(entry_flow))

    # 5. Technical Skills
    tech_groups = _flatten_tech_skills(data.get("technical_skills"))
    if tech_groups:
        _add_section_header(story, "Technical Skills", styles, template)
        for grp_label, grp_items in tech_groups:
            line = f"<b>{_esc(grp_label)}:</b> {_esc(', '.join(grp_items))}"
            story.append(Paragraph(line, styles["body"]))

    # 6. Projects
    projects = [
        p
        for p in _non_empty_list(data.get("projects"))
        if isinstance(p, dict)
        and any(_safe_str(p.get(k)) for k in ("name", "description", "technologies", "role", "key_features", "outcome", "github_url", "live_demo_url"))
    ]
    if projects:
        _add_section_header(story, "Projects", styles, template)
        for proj in projects:
            proj_flow = []
            proj_name = _safe_str(proj.get("name")) or "Project"
            role = _safe_str(proj.get("role"))
            header_text = f"{_esc(proj_name)}" + (f"  <font color='#4B5563'>({_esc(role)})</font>" if role else "")
            proj_flow.append(Paragraph(header_text, styles["entry_title"]))

            meta_bits = []
            if _safe_str(proj.get("technologies")):
                meta_bits.append(f"<b>Technologies:</b> {_esc(proj.get('technologies'))}")
            if _safe_str(proj.get("github_url")):
                meta_bits.append(f"<b>GitHub:</b> {_esc(proj.get('github_url'))}")
            if _safe_str(proj.get("live_demo_url")):
                meta_bits.append(f"<b>Live Demo:</b> {_esc(proj.get('live_demo_url'))}")
            if meta_bits:
                proj_flow.append(Paragraph("  |  ".join(meta_bits), styles["entry_sub"]))

            if _safe_str(proj.get("description")):
                proj_flow.append(Paragraph(_esc(proj.get("description")).replace("\n", "<br/>"), styles["body"]))
            if _safe_str(proj.get("key_features")):
                proj_flow.append(Paragraph("<b>Key Features:</b>", styles["body"]))
                proj_flow.extend(_lines_to_bullets(proj.get("key_features"), styles))
            if _safe_str(proj.get("outcome")):
                proj_flow.append(Paragraph(f"<b>Outcome:</b> {_esc(proj.get('outcome'))}", styles["body"]))
            proj_flow.append(Spacer(1, 3))
            story.append(KeepTogether(proj_flow))

    # 7. Internships / Work Experience
    experiences = [
        ex
        for ex in _non_empty_list(data.get("experience"))
        if isinstance(ex, dict)
        and any(_safe_str(ex.get(k)) for k in ("organization", "position", "employment_type", "start_date", "end_date", "responsibilities", "description"))
    ]
    if show_experience and experiences:
        _add_section_header(story, "Internships & Work Experience", styles, template)
        for ex in experiences:
            ex_flow = []
            pos = _safe_str(ex.get("position")) or "Intern"
            org = _safe_str(ex.get("organization"))
            emp_type = _safe_str(ex.get("employment_type"))
            left_txt = pos + (f" — {org}" if org else "") + (f" ({emp_type})" if emp_type else "")
            dates = " - ".join([d for d in [_safe_str(ex.get("start_date")), _safe_str(ex.get("end_date"))] if d])

            ex_tbl = Table(
                [[Paragraph(_esc(left_txt), styles["entry_title"]), Paragraph(_esc(dates), styles["meta_right"])]],
                colWidths=[content_w * 0.70, content_w * 0.30],
            )
            ex_tbl.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, -1), COLOR_WHITE),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 0),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                        ("TOPPADDING", (0, 0), (-1, -1), 1),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
                    ]
                )
            )
            ex_flow.append(ex_tbl)
            if _safe_str(ex.get("description")):
                ex_flow.append(Paragraph(_esc(ex.get("description")).replace("\n", "<br/>"), styles["body"]))
            if _safe_str(ex.get("responsibilities")):
                ex_flow.extend(_lines_to_bullets(ex.get("responsibilities"), styles))
            ex_flow.append(Spacer(1, 3))
            story.append(KeepTogether(ex_flow))

    # 8. Certifications (display details only; never embed uploaded certificate documents)
    certs = [
        c
        for c in _non_empty_list(data.get("certifications"))
        if isinstance(c, dict)
        and any(_safe_str(c.get(k)) for k in ("name", "organization", "completion_date", "certificate_id", "verification_url", "file_name", "file_id"))
    ]
    if certs:
        _add_section_header(story, "Certifications", styles, template)
        for c in certs:
            c_name = _safe_str(c.get("name"))
            if not c_name:
                uploaded_name = _safe_str(c.get("file_name"))
                c_name = uploaded_name.rsplit(".", 1)[0].replace("_", " ").replace("-", " ").strip() if uploaded_name else "Certification"
            c_name = c_name or "Certification"
            org = _safe_str(c.get("organization"))
            c_date = _safe_str(c.get("completion_date"))
            cid = _safe_str(c.get("certificate_id"))
            vurl = _safe_str(c.get("verification_url"))

            title_line = f"<b>{_esc(c_name)}</b>" + (f" — {_esc(org)}" if org else "")
            meta_pieces = []
            if c_date:
                meta_pieces.append(f"Completed: {_esc(c_date)}")
            if cid:
                meta_pieces.append(f"ID: {_esc(cid)}")
            if vurl:
                meta_pieces.append(f"Verify: {_esc(vurl)}")
            if _safe_str(c.get("file_id")) or _safe_str(c.get("file_name")):
                file_label = _safe_str(c.get("file_name")) or "Uploaded certificate"
                meta_pieces.append(f"Document: {_esc(file_label)}")

            c_flow = [Paragraph(title_line, styles["entry_title"])]
            if meta_pieces:
                c_flow.append(Paragraph("  |  ".join(meta_pieces), styles["entry_sub"]))
            c_flow.append(Spacer(1, 2))
            story.append(KeepTogether(c_flow))

    # 9. Achievements
    achievements = [
        a
        for a in _non_empty_list(data.get("achievements"))
        if (isinstance(a, dict) and any(_safe_str(a.get(k)) for k in ("title", "category", "year", "description")))
        or (isinstance(a, str) and a.strip())
    ]
    if achievements:
        _add_section_header(story, "Achievements", styles, template)
        for a in achievements:
            if isinstance(a, str):
                story.append(Paragraph(f"• {_esc(a)}", styles["bullet"]))
            else:
                a_title = _safe_str(a.get("title"))
                a_cat = _safe_str(a.get("category"))
                a_year = _safe_str(a.get("year"))
                a_desc = _safe_str(a.get("description"))
                head = f"<b>{_esc(a_title or a_cat)}</b>"
                if a_cat and a_title:
                    head += f" ({_esc(a_cat)})"
                if a_year:
                    head += f" — {_esc(a_year)}"
                a_flow = [Paragraph(f"• {head}", styles["bullet"])]
                if a_desc:
                    a_flow.append(Paragraph(_esc(a_desc), styles["entry_sub"]))
                story.append(KeepTogether(a_flow))

    # 10. Soft Skills
    soft_skills = _flatten_soft_skills(data.get("soft_skills"))
    if soft_skills:
        _add_section_header(story, "Soft Skills", styles, template)
        story.append(Paragraph(_esc(", ".join(soft_skills)), styles["body"]))

    # 11. Hobbies & Interests
    hobby_groups = _flatten_hobbies(data.get("hobbies"))
    if hobby_groups:
        _add_section_header(story, "Hobbies & Interests", styles, template)
        for grp_label, vals in hobby_groups:
            story.append(Paragraph(f"<b>{_esc(grp_label)}:</b> {_esc(', '.join(vals))}", styles["body"]))

    # 12. Languages Known
    languages = [
        lang
        for lang in _non_empty_list(data.get("languages"))
        if isinstance(lang, dict) and _safe_str(lang.get("language"))
    ]
    if languages:
        _add_section_header(story, "Languages Known", styles, template)
        lang_text = ", ".join(
            f"{_esc(l.get('language'))} ({_esc(l.get('proficiency') or 'Basic')})" for l in languages
        )
        story.append(Paragraph(lang_text, styles["body"]))

    # 13. Extracurricular Activities
    extras = [
        ex
        for ex in _non_empty_list(data.get("extracurricular"))
        if isinstance(ex, dict)
        and any(_safe_str(ex.get(k)) for k in ("category", "title", "organization", "year", "description"))
    ]
    if extras:
        _add_section_header(story, "Extracurricular Activities", styles, template)
        for ex in extras:
            cat = _safe_str(ex.get("category"))
            title = _safe_str(ex.get("title")) or cat or "Activity"
            org = _safe_str(ex.get("organization"))
            yr = _safe_str(ex.get("year"))
            desc = _safe_str(ex.get("description"))
            head = f"<b>{_esc(title)}</b>"
            if cat and cat != title:
                head += f" [{_esc(cat)}]"
            if org:
                head += f" — {_esc(org)}"
            if yr:
                head += f" ({_esc(yr)})"
            ex_flow = [Paragraph(f"• {head}", styles["bullet"])]
            if desc:
                ex_flow.append(Paragraph(_esc(desc), styles["entry_sub"]))
            story.append(KeepTogether(ex_flow))

    # 14. Personal Details (Optional)
    pd = data.get("personal_details") or {}
    pd_visibility = data.get("personal_detail_visibility") or {}
    if not isinstance(pd_visibility, dict):
        pd_visibility = {}
    pd_items = [
        ("Date of Birth", _format_date_of_birth(pd.get("date_of_birth")) if pd_visibility.get("date_of_birth", False) else ""),
        ("Gender", _safe_str(pd.get("gender")) if pd_visibility.get("gender", False) else ""),
        ("Marital Status", _safe_str(pd.get("marital_status")) if pd_visibility.get("marital_status", False) else ""),
        ("Nationality", _safe_str(pd.get("nationality")) if pd_visibility.get("nationality", True) else ""),
        ("Current Location", _safe_str(pd.get("current_location")) if pd_visibility.get("current_location", True) else ""),
        ("Additional Portfolio", _safe_str(pd.get("additional_portfolio_url")) if pd_visibility.get("additional_portfolio_url", True) else ""),
    ]
    pd_items = [(k, v) for k, v in pd_items if v]
    if show_personal_details and pd_items:
        _add_section_header(story, "Personal Details", styles, template)
        for k, v in pd_items:
            story.append(Paragraph(f"<b>{_esc(k)}:</b> {_esc(v)}", styles["body"]))

    # 15. Declaration (Optional)
    decl = data.get("declaration") or {}
    decl_text = _safe_str(decl.get("text"))
    decl_place = _safe_str(decl.get("place"))
    decl_date = _safe_str(decl.get("date"))
    decl_sig = _safe_str(decl.get("signature_name"))
    if show_declaration and any([decl_text, decl_place, decl_date, decl_sig]):
        _add_section_header(story, "Declaration", styles, template)
        decl_flow = []
        if decl_text:
            decl_flow.append(Paragraph(_esc(decl_text).replace("\n", "<br/>"), styles["body"]))
        footer_left = []
        if decl_place:
            footer_left.append(f"Place: {_esc(decl_place)}")
        if decl_date:
            footer_left.append(f"Date: {_esc(decl_date)}")
        left_p = Paragraph("<br/>".join(footer_left), styles["entry_sub"]) if footer_left else Paragraph("", styles["entry_sub"])
        right_p = Paragraph(f"<b>{_esc(decl_sig)}</b>" if decl_sig else "", styles["meta_right"])
        sig_tbl = Table([[left_p, right_p]], colWidths=[content_w * 0.60, content_w * 0.40])
        sig_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), COLOR_WHITE),
                    ("VALIGN", (0, 0), (-1, -1), "BOTTOM"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        decl_flow.append(sig_tbl)
        story.append(KeepTogether(decl_flow))

    doc.build(story, onFirstPage=_draw_white_page, onLaterPages=_draw_white_page)
    return buffer.getvalue()
