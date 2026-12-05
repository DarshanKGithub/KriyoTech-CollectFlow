from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def render_quote(quote):
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, title=quote.reference, leftMargin=36, rightMargin=36)
    styles = getSampleStyleSheet()

    def paragraph(text, style='BodyText'):
        return Paragraph(escape(str(text)).replace('\n', '<br/>'), styles[style])

    story = [
        paragraph(quote.lead.tenant.name, 'Heading2'),
        paragraph('Quotation', 'Title'),
        paragraph(quote.title, 'Heading2'),
        paragraph(f'Reference: {quote.reference}'),
        paragraph(f'Status: {quote.tracking_status.title()} · Valid until: {quote.valid_until:%d %b %Y}'),
        paragraph(f'Prepared for: {quote.company_name}'),
    ]
    if quote.contact_name or quote.email:
        story.append(paragraph(' · '.join(filter(None, (quote.contact_name, quote.email)))))
    story.append(Spacer(1, 12))
    rows = [['Description', 'Quantity', 'Unit price (INR)', 'Amount (INR)']]
    for line in quote.lines.all():
        rows.append(
            [paragraph(line.description), f'{line.quantity:f}', f'{line.unit_price:,.2f}', f'{line.amount:,.2f}']
        )
    table = Table(rows, colWidths=(doc.width - 228, 55, 82, 91), repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#e5efe6')),
                ('VALIGN', (0, 0), (-1, -1), 'TOP'),
                ('ALIGN', (1, 1), (-1, -1), 'RIGHT'),
                ('LINEBELOW', (0, 0), (-1, -1), 0.5, colors.HexColor('#dce5e0')),
            ]
        )
    )
    story.extend([table, Spacer(1, 12), paragraph(f'Quoted total: INR {quote.total:,.2f}', 'Heading2')])
    if quote.terms:
        story.extend([paragraph('Terms', 'Heading3'), paragraph(quote.terms)])
    doc.build(story)
    buffer.seek(0)
    return buffer
