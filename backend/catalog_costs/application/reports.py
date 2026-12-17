from tempfile import SpooledTemporaryFile
from xml.sax.saxutils import escape

from django.conf import settings
from django.utils import timezone
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from catalog_costs.models import Component, StockMovement
from organizations.application.access import OrganizationContext

FONT = "MachineCoreSans"
BOLD = "MachineCoreSansBold"


def _fonts():
    if FONT not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(FONT, "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
        pdfmetrics.registerFont(
            TTFont(BOLD, "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
        )


def _text(value):
    return escape(str(value if value is not None else "—"))


def _timestamp(value):
    return timezone.localtime(value).strftime("%d.%m.%Y %H:%M:%S")


def _parts(context):
    return Component.objects.filter(organization=context.organization).order_by("name", "id")


def _qr_url(number):
    return f"{settings.FRONTEND_BASE_URL.rstrip('/')}/app/warehouse/parts/{number}"


def _qr_drawing(value, size):
    widget = QrCodeWidget(value)
    x0, y0, x1, y1 = widget.getBounds()
    drawing = Drawing(size, size, transform=[
        size / (x1 - x0), 0, 0, size / (y1 - y0),
        -x0 * size / (x1 - x0), -y0 * size / (y1 - y0),
    ])
    drawing.add(widget)
    return drawing


def qr_labels_pdf(context: OrganizationContext):
    _fonts()
    output = SpooledTemporaryFile(max_size=5 * 1024 * 1024)
    pdf = canvas.Canvas(output, pagesize=A4)
    pdf.setTitle("Etykiety QR części")
    width, height = A4
    margin, gap = 14 * mm, 4 * mm
    card_width = (width - 2 * margin - gap) / 2
    card_height = 78 * mm
    count = 0

    def heading():
        pdf.setFont(BOLD, 14)
        pdf.drawString(margin, height - 14 * mm, "Etykiety QR części")
        pdf.setFont(FONT, 8)
        pdf.drawRightString(width - margin, height - 14 * mm, f"Strona {pdf.getPageNumber()}")

    heading()
    for part in _parts(context).iterator():
        slot = count % 6
        if count and slot == 0:
            pdf.showPage()
            heading()
        column, row = slot % 2, slot // 2
        x = margin + column * (card_width + gap)
        y = height - 22 * mm - (row + 1) * card_height - row * gap
        pdf.setStrokeColor(colors.HexColor("#aab3bd"))
        pdf.roundRect(x, y, card_width, card_height, 3 * mm, stroke=1, fill=0)
        qr_size = 48 * mm
        renderPDF.draw(_qr_drawing(_qr_url(part.warehouse_number), qr_size), pdf,
                       x + (card_width - qr_size) / 2, y + 25 * mm)
        pdf.setFillColor(colors.black)
        name = part.name
        pdf.setFont(BOLD, 10)
        while name and pdfmetrics.stringWidth(name, BOLD, 10) > card_width - 8 * mm:
            name = name[:-1]
        if name != part.name:
            name = name[:-1] + "…"
        pdf.drawCentredString(x + card_width / 2, y + 19 * mm, name)
        pdf.setFont(FONT, 9)
        pdf.drawCentredString(x + card_width / 2, y + 13 * mm, f"ID {part.warehouse_number}")
        if part.is_archived:
            pdf.drawCentredString(x + card_width / 2, y + 7 * mm, "Zarchiwizowana")
        count += 1
    if not count:
        pdf.setFont(FONT, 10)
        pdf.drawString(margin, height - 28 * mm, "Brak części w katalogu.")
    pdf.save()
    output.seek(0)
    return output


def _table_pdf(title, organization, headers, rows, widths, page_size=A4):
    _fonts()
    output = SpooledTemporaryFile(max_size=5 * 1024 * 1024)
    document = SimpleDocTemplate(output, pagesize=page_size, leftMargin=14 * mm,
                                 rightMargin=14 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                                 title=title)
    body = ParagraphStyle("body", fontName=FONT, fontSize=8, leading=11, alignment=TA_LEFT,
                          splitLongWords=True)
    heading = ParagraphStyle("heading", fontName=BOLD, fontSize=16, leading=21, spaceAfter=8)
    sub = ParagraphStyle("sub", fontName=FONT, fontSize=9, leading=13, spaceAfter=10)
    header = ParagraphStyle("header", fontName=BOLD, fontSize=8, leading=11,
                            textColor=colors.white)
    data = [[Paragraph(_text(item), header) for item in headers]]
    data.extend([Paragraph(_text(item), body) for item in row] for row in rows)
    table = LongTable(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263b50")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#eef2f5")]),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story = [
        Paragraph(_text(title), heading),
        Paragraph(f"{_text(organization.name)} · {_timestamp(timezone.now())}", sub),
        Spacer(1, 3 * mm), table,
    ]

    def footer(pdf, doc):
        pdf.setFont(FONT, 8)
        pdf.drawRightString(page_size[0] - 14 * mm, 9 * mm, f"Strona {doc.page}")

    document.build(story, onFirstPage=footer, onLaterPages=footer)
    output.seek(0)
    return output


def inventory_pdf(context: OrganizationContext):
    rows = (
        (part.name, part.part_number or "—", part.warehouse_number, part.stock_quantity,
         "Archiwum" if part.is_archived else "Aktywna")
        for part in _parts(context).iterator()
    )
    return _table_pdf("Raport inwentaryzacji", context.organization,
                      ["Nazwa części", "Numer producenta", "ID", "Sztuki", "Status"], rows,
                      [155, 105, 78, 45, 80])


def audit_pdf(context: OrganizationContext):
    movements = StockMovement.objects.filter(
        organization=context.organization, component__organization=context.organization
    ).select_related("component", "actor").order_by("-created_at", "-id")
    rows = (
        (_timestamp(move.created_at), move.component.name, move.component.warehouse_number,
         "Dodano" if move.delta > 0 else "Pobrano", abs(move.delta),
         f"{move.previous_quantity} → {move.new_quantity}", move.actor.email if move.actor else "—")
        for move in movements.iterator()
    )
    return _table_pdf("Audyt ruchów magazynowych", context.organization,
                      ["Data i godzina", "Część", "ID", "Operacja", "Sztuki", "Stan", "Użytkownik"],
                      rows, [100, 145, 75, 65, 45, 75, 165], landscape(A4))
