import base64
import io
import re
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    Image as ReportImage,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


CRIMSON = colors.HexColor("#c9243b")
INK = colors.HexColor("#171717")
MUTED = colors.HexColor("#666666")


def _paragraph(value: object, style: ParagraphStyle) -> Paragraph:
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", str(value))
    return Paragraph(escape(cleaned.encode("cp1252", errors="replace").decode("cp1252")), style)


def build_pdf_report(analysis: dict) -> bytes:
    output = io.BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=22 * mm,
        bottomMargin=20 * mm,
        title="AI Image Detector — Analysis Report",
        author="AI Image Detector",
    )
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=22,
        leading=27,
        textColor=INK,
        alignment=TA_CENTER,
        spaceAfter=4 * mm,
    ))
    styles.add(ParagraphStyle(
        name="Section",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=16,
        textColor=CRIMSON,
        spaceBefore=5 * mm,
        spaceAfter=2 * mm,
    ))
    styles.add(ParagraphStyle(
        name="BodySmall",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=INK,
        wordWrap="CJK",
    ))
    styles.add(ParagraphStyle(
        name="Footnote",
        parent=styles["BodyText"],
        fontName="Helvetica",
        fontSize=8,
        leading=11,
        textColor=MUTED,
    ))
    styles.add(ParagraphStyle(
        name="Header",
        parent=styles["BodyText"],
        fontName="Helvetica-Bold",
        fontSize=8,
        leading=10,
        textColor=colors.white,
    ))

    body = styles["BodySmall"]
    header = styles["Header"]
    story = [
        Paragraph("AI IMAGE DETECTOR", styles["ReportTitle"]),
        Paragraph("LOCAL IMAGE ANALYSIS / REPORT", styles["Footnote"]),
        Spacer(1, 5 * mm),
        HRFlowable(width="100%", thickness=1.5, color=CRIMSON),
        Paragraph("Analysis summary", styles["Section"]),
    ]
    summary = [
        [ _paragraph("Classification", header), _paragraph(analysis["classification"], body) ],
        [ _paragraph("AI-generated score", header), _paragraph(f'{analysis["ai_score"]:.1%}', body) ],
        [ _paragraph("Likely real score", header), _paragraph(f'{analysis["real_score"]:.1%}', body) ],
        [ _paragraph("Model", header), _paragraph(analysis["model_id"], body) ],
        [ _paragraph("File", header), _paragraph(analysis["filename"], body) ],
        [
            _paragraph("Image", header),
            _paragraph(
                f'{analysis["image"]["format"]} · '
                f'{analysis["image"]["width"]} × {analysis["image"]["height"]}',
                body,
            ),
        ],
        [ _paragraph("Analyzed at (UTC)", header), _paragraph(analysis["analyzed_at"], body) ],
    ]
    summary_table = Table(summary, colWidths=[48 * mm, 122 * mm], repeatRows=0)
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), INK),
        ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#f4f4f4")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([summary_table, Paragraph("Content Credentials & metadata", styles["Section"])])
    c2pa = analysis["c2pa"]
    story.append(_paragraph(
        f'C2PA: {c2pa["status"]}. {c2pa["details"]}',
        body,
    ))
    if analysis["software_flags"]:
        story.append(Spacer(1, 2 * mm))
        story.append(_paragraph("Software tag flags: " + "; ".join(analysis["software_flags"]), body))

    metadata = analysis["metadata"]
    if metadata:
        rows = [[_paragraph("EXIF field", header), _paragraph("Value", header)]]
        rows.extend([
            [_paragraph(key, body), _paragraph(value, body)]
            for key, value in metadata.items()
        ])
        metadata_table = Table(rows, colWidths=[48 * mm, 122 * mm], repeatRows=1)
        metadata_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), INK),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f4f4f4")]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#dddddd")),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend([Spacer(1, 3 * mm), metadata_table])
    else:
        story.append(_paragraph(
            "No EXIF metadata was found. Missing metadata alone is not evidence that an image is AI-generated.",
            styles["Footnote"],
        ))

    story.extend([
        Paragraph("File fingerprints", styles["Section"]),
    ])
    hash_rows = [
        [_paragraph("SHA-256", header), _paragraph(analysis["hashes"]["sha256"], body)],
        [_paragraph("MD5", header), _paragraph(analysis["hashes"]["md5"], body)],
    ]
    hash_table = Table(hash_rows, colWidths=[30 * mm, 140 * mm])
    hash_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), INK),
        ("BACKGROUND", (1, 0), (1, -1), colors.HexColor("#f4f4f4")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.white),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.extend([
        hash_table,
    ])
    heatmap_preview = analysis.get("heatmap_report_preview")
    if heatmap_preview:
        preview = ReportImage(io.BytesIO(base64.b64decode(heatmap_preview)))
        preview.drawWidth = 120 * mm
        preview.drawHeight = min(
            85 * mm,
            preview.drawWidth * preview.imageHeight / preview.imageWidth,
        )
        story.extend([
            Paragraph("Model sensitivity map", styles["Section"]),
            _paragraph(
                f'{analysis.get("heatmap_method") or "Model heatmap"}: '
                "highlighted regions show model sensitivity only, not proof of image origin.",
                styles["Footnote"],
            ),
            Spacer(1, 2 * mm),
            preview,
        ])
    story.append(Paragraph("Interpretation limits", styles["Section"]))
    story.extend(
        _paragraph(limit, styles["Footnote"])
        for limit in analysis["limitations"]
    )
    story.extend([
        Spacer(1, 3 * mm),
        _paragraph(
            "Error Level Analysis is an editing clue only and cannot establish authenticity.",
            styles["Footnote"],
        ),
    ])
    document.build(story, onFirstPage=_draw_page, onLaterPages=_draw_page)
    return output.getvalue()


def _draw_page(canvas, document) -> None:
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#dddddd"))
    canvas.setLineWidth(0.5)
    canvas.line(20 * mm, 15 * mm, A4[0] - 20 * mm, 15 * mm)
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(MUTED)
    canvas.drawString(20 * mm, 10 * mm, "AI IMAGE DETECTOR · LOCAL ANALYSIS")
    canvas.drawRightString(A4[0] - 20 * mm, 10 * mm, f"Page {document.page}")
    canvas.restoreState()
