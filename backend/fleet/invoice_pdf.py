"""
Server-side GST Tax Invoice PDF generator for KriyoPay Fleet module.
Generates an official A4 GST Tax Invoice compliant with CBIC / GTA rules.
"""

from __future__ import annotations

import io
from decimal import Decimal

from PIL import Image, ImageDraw, ImageFont


def _font(size: int, bold: bool = False):
    try:
        font_name = 'arialbd.ttf' if bold else 'arial.ttf'
        return ImageFont.truetype(font_name, size)
    except Exception:
        return ImageFont.load_default()


def render_transport_invoice_pdf(invoice) -> bytes:
    """
    Renders an official A4 GST Tax Invoice PDF.
    A4 at 150 DPI: 1240 x 1754 px
    """
    WIDTH, HEIGHT = 1240, 1754
    img = Image.new('RGB', (WIDTH, HEIGHT), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    PRIMARY = (22, 115, 74)  # Deep forest green
    DARK = (22, 35, 28)  # Near black
    MUTED = (82, 102, 89)  # Gray green
    LIGHT_BG = (244, 247, 245)  # Light gray tint
    BORDER_COLOR = (210, 222, 214)

    # Margins
    M_LEFT = 60
    M_RIGHT = WIDTH - 60
    CONTENT_WIDTH = M_RIGHT - M_LEFT

    order = getattr(invoice, 'order', None)
    customer = getattr(invoice, 'customer', None)
    trip = getattr(invoice, 'trip', None)
    tenant = getattr(invoice, 'tenant', None)

    # 1. Outer Border
    draw.rectangle([40, 40, WIDTH - 40, HEIGHT - 40], outline=BORDER_COLOR, width=2)

    # 2. Header Banner
    draw.rectangle([40, 40, WIDTH - 40, 130], fill=PRIMARY)
    draw.text((60, 55), 'TAX INVOICE', font=_font(32, bold=True), fill=(255, 255, 255))
    draw.text((60, 95), 'GOODS TRANSPORT AGENCY (GTA)', font=_font(15), fill=(210, 240, 225))

    # Right side of header: Invoice Number & Date
    inv_num_text = f'Invoice #: {invoice.invoice_number}'
    draw.text((M_RIGHT - 360, 55), inv_num_text, font=_font(22, bold=True), fill=(255, 255, 255))
    inv_date_str = (
        invoice.invoice_date.strftime('%d-%b-%Y')
        if hasattr(invoice.invoice_date, 'strftime')
        else str(invoice.invoice_date)
    )
    draw.text((M_RIGHT - 360, 85), f'Date: {inv_date_str}', font=_font(15), fill=(210, 240, 225))
    due_date_str = (
        invoice.due_date.strftime('%d-%b-%Y')
        if getattr(invoice, 'due_date', None) and hasattr(invoice.due_date, 'strftime')
        else 'Immediate'
    )
    draw.text((M_RIGHT - 360, 105), f'Due Date: {due_date_str}', font=_font(14), fill=(210, 240, 225))

    y = 150

    # 3. Two Column Meta Box: Transport Provider (Left) & Customer / Consignee (Right)
    col_width = (CONTENT_WIDTH - 20) // 2
    box_height = 170

    # Provider Box (Left)
    draw.rectangle([M_LEFT, y, M_LEFT + col_width, y + box_height], outline=BORDER_COLOR, fill=LIGHT_BG, width=1)
    draw.rectangle([M_LEFT, y, M_LEFT + col_width, y + 32], fill=(230, 238, 233))
    draw.text((M_LEFT + 15, y + 8), 'TRANSPORT PROVIDER (ISSUER)', font=_font(14, bold=True), fill=PRIMARY)

    tenant_name = getattr(tenant, 'name', 'KriyoPay Logistics')
    draw.text((M_LEFT + 15, y + 42), tenant_name, font=_font(18, bold=True), fill=DARK)
    draw.text((M_LEFT + 15, y + 70), 'Goods Transport Agency Services', font=_font(14), fill=MUTED)
    draw.text(
        (M_LEFT + 15, y + 92),
        f'GSTIN: {getattr(tenant, "gstin", "URP / Not Provided")}',
        font=_font(14, bold=True),
        fill=DARK,
    )
    rcm_text = 'Reverse Charge: YES' if getattr(invoice, 'is_rcm', False) else 'Reverse Charge: NO'
    draw.text((M_LEFT + 15, y + 115), rcm_text, font=_font(14), fill=DARK)

    # Customer Box (Right)
    cust_x = M_LEFT + col_width + 20
    draw.rectangle([cust_x, y, cust_x + col_width, y + box_height], outline=BORDER_COLOR, fill=LIGHT_BG, width=1)
    draw.rectangle([cust_x, y, cust_x + col_width, y + 32], fill=(230, 238, 233))
    draw.text((cust_x + 15, y + 8), 'BILLED TO (CUSTOMER)', font=_font(14, bold=True), fill=PRIMARY)

    cust_name = getattr(customer, 'name', '') or getattr(invoice, 'customer_name', 'Customer')
    draw.text((cust_x + 15, y + 42), cust_name, font=_font(18, bold=True), fill=DARK)
    cust_gstin = getattr(customer, 'gstin', '') or 'Unregistered Person'
    draw.text((cust_x + 15, y + 70), f'GSTIN: {cust_gstin}', font=_font(14, bold=True), fill=DARK)
    draw.text((cust_x + 15, y + 92), f'Phone: {getattr(customer, "phone", "—")}', font=_font(14), fill=MUTED)
    draw.text((cust_x + 15, y + 115), f'Email: {getattr(customer, "email", "—")}', font=_font(14), fill=MUTED)

    y += box_height + 20

    # 4. Shipment & Route Details Banner
    route_height = 80
    draw.rectangle([M_LEFT, y, M_RIGHT, y + route_height], outline=BORDER_COLOR, fill=LIGHT_BG, width=1)
    draw.text((M_LEFT + 15, y + 12), 'ROUTE & SHIPMENT REFERENCE', font=_font(13, bold=True), fill=PRIMARY)

    col3_w = CONTENT_WIDTH // 3
    origin = getattr(order, 'origin', '') or 'Origin'
    destination = getattr(order, 'destination', '') or 'Destination'
    vehicle_no = ''
    if trip and getattr(trip, 'vehicle', None):
        vehicle_no = getattr(trip.vehicle, 'registration_number', '')
    elif trip:
        vehicle_no = getattr(trip, 'vehicle_registration', '')

    draw.text((M_LEFT + 15, y + 35), f'Origin: {origin}', font=_font(15, bold=True), fill=DARK)
    draw.text((M_LEFT + 15, y + 55), f'Destination: {destination}', font=_font(15, bold=True), fill=DARK)

    draw.text(
        (M_LEFT + col3_w, y + 35),
        f'Trip #: {getattr(trip, "trip_number", "N/A")}',
        font=_font(15, bold=True),
        fill=DARK,
    )
    draw.text((M_LEFT + col3_w, y + 55), f'Vehicle: {vehicle_no or "Unassigned"}', font=_font(15), fill=DARK)

    draw.text(
        (M_LEFT + col3_w * 2, y + 35),
        f'Order #: {getattr(order, "order_number", "N/A")}',
        font=_font(15, bold=True),
        fill=DARK,
    )
    draw.text(
        (M_LEFT + col3_w * 2, y + 55),
        f'Cargo: {getattr(order, "cargo_description", "General Freight")}',
        font=_font(15),
        fill=DARK,
    )

    y += route_height + 25

    # 5. Services / Goods Line Items Table Header
    tbl_y = y
    row_h = 36
    draw.rectangle([M_LEFT, tbl_y, M_RIGHT, tbl_y + row_h], fill=PRIMARY)

    c_sno = M_LEFT + 15
    c_desc = M_LEFT + 70
    c_sac = M_LEFT + 550
    c_qty = M_LEFT + 680
    c_rate = M_LEFT + 800
    c_amt = M_RIGHT - 140

    draw.text((c_sno, tbl_y + 10), '#', font=_font(14, bold=True), fill=(255, 255, 255))
    draw.text((c_desc, tbl_y + 10), 'SERVICE DESCRIPTION', font=_font(14, bold=True), fill=(255, 255, 255))
    draw.text((c_sac, tbl_y + 10), 'SAC CODE', font=_font(14, bold=True), fill=(255, 255, 255))
    draw.text((c_qty, tbl_y + 10), 'QTY', font=_font(14, bold=True), fill=(255, 255, 255))
    draw.text((c_rate, tbl_y + 10), 'RATE (₹)', font=_font(14, bold=True), fill=(255, 255, 255))
    draw.text((c_amt, tbl_y + 10), 'AMOUNT (₹)', font=_font(14, bold=True), fill=(255, 255, 255))

    tbl_y += row_h

    # Line item row
    amount = Decimal(str(invoice.amount or 0))
    taxable = Decimal(str(invoice.taxable_amount or invoice.amount or 0))
    gst_rate = Decimal(str(getattr(invoice, 'gst_rate', Decimal('5.00')) or Decimal('5.00')))
    cgst = Decimal(str(getattr(invoice, 'cgst_amount', 0) or 0))
    sgst = Decimal(str(getattr(invoice, 'sgst_amount', 0) or 0))
    igst = Decimal(str(getattr(invoice, 'igst_amount', 0) or 0))

    draw.rectangle([M_LEFT, tbl_y, M_RIGHT, tbl_y + row_h + 10], outline=BORDER_COLOR, fill=(255, 255, 255), width=1)
    draw.text((c_sno, tbl_y + 10), '1', font=_font(15), fill=DARK)
    desc = f'Freight Transportation Charges - {origin} to {destination}'
    draw.text((c_desc, tbl_y + 10), desc[:48], font=_font(15, bold=True), fill=DARK)
    draw.text((c_sac, tbl_y + 10), '996511', font=_font(15), fill=DARK)
    draw.text((c_qty, tbl_y + 10), '1 Trip', font=_font(15), fill=DARK)
    draw.text((c_rate, tbl_y + 10), f'{taxable:,.2f}', font=_font(15), fill=DARK)
    draw.text((c_amt, tbl_y + 10), f'{taxable:,.2f}', font=_font(15, bold=True), fill=DARK)

    tbl_y += row_h + 20

    # 6. Tax Breakdown & Totals Box
    summary_w = 460
    sum_x = M_RIGHT - summary_w

    def draw_total_row(label: str, val_str: str, bold: bool = False, bg: tuple | None = None):
        nonlocal tbl_y
        h = 32
        if bg:
            draw.rectangle([sum_x, tbl_y, M_RIGHT, tbl_y + h], fill=bg)
        draw.rectangle([sum_x, tbl_y, M_RIGHT, tbl_y + h], outline=BORDER_COLOR, width=1)
        draw.text((sum_x + 15, tbl_y + 7), label, font=_font(14, bold=bold), fill=DARK)
        draw.text((M_RIGHT - 140, tbl_y + 7), val_str, font=_font(14, bold=bold), fill=DARK)
        tbl_y += h

    draw_total_row('Taxable Subtotal', f'₹ {taxable:,.2f}')
    if cgst > 0 or sgst > 0:
        draw_total_row(f'CGST ({gst_rate / 2:.1f}%)', f'₹ {cgst:,.2f}')
        draw_total_row(f'SGST ({gst_rate / 2:.1f}%)', f'₹ {sgst:,.2f}')
    elif igst > 0:
        draw_total_row(f'IGST ({gst_rate:.1f}%)', f'₹ {igst:,.2f}')
    else:
        # RCM or 0%
        draw_total_row('GST Tax (under RCM by Recipient)', '₹ 0.00')

    draw_total_row('Total Invoice Amount', f'₹ {amount:,.2f}', bold=True, bg=(230, 242, 235))

    # Notes & Bank remittance box on left of totals
    bank_box_w = CONTENT_WIDTH - summary_w - 20
    draw.rectangle([M_LEFT, y + row_h + 20, M_LEFT + bank_box_w, tbl_y], outline=BORDER_COLOR, fill=LIGHT_BG, width=1)
    draw.text(
        (M_LEFT + 15, y + row_h + 30), 'PAYMENT & REMITTANCE INSTRUCTIONS', font=_font(13, bold=True), fill=PRIMARY
    )
    draw.text((M_LEFT + 15, y + row_h + 55), 'Account Name: KriyoPay Fleet Operations', font=_font(13), fill=DARK)
    draw.text((M_LEFT + 15, y + row_h + 75), 'Bank: HDFC Bank · Branch: Mumbai', font=_font(13), fill=DARK)
    draw.text((M_LEFT + 15, y + row_h + 95), 'Account Number: 50200012345678', font=_font(13, bold=True), fill=DARK)
    draw.text((M_LEFT + 15, y + row_h + 115), 'IFSC: HDFC0000123', font=_font(13, bold=True), fill=DARK)

    # 7. Terms & Declarations
    term_y = tbl_y + 30
    draw.text((M_LEFT, term_y), 'DECLARATIONS & TERMS:', font=_font(13, bold=True), fill=PRIMARY)
    terms = [
        '1. Goods Transport Agency (GTA) service under Heading 996511.',
        '2. Payment is due within the stipulated credit terms from the invoice date.',
        '3. Any discrepancies must be notified within 7 days of invoice receipt.',
    ]
    for i, t in enumerate(terms):
        draw.text((M_LEFT, term_y + 20 + (i * 18)), t, font=_font(12), fill=MUTED)

    # 8. Signatures
    sig_y = HEIGHT - 180
    draw.line([M_LEFT, sig_y, M_LEFT + 280, sig_y], fill=MUTED, width=1)
    draw.text((M_LEFT, sig_y + 8), 'Customer Acknowledgment', font=_font(13, bold=True), fill=DARK)
    draw.text((M_LEFT, sig_y + 26), 'Signature & Company Stamp', font=_font(11), fill=MUTED)

    draw.line([M_RIGHT - 280, sig_y, M_RIGHT, sig_y], fill=MUTED, width=1)
    draw.text((M_RIGHT - 280, sig_y + 8), f'For {tenant_name}', font=_font(13, bold=True), fill=DARK)
    draw.text((M_RIGHT - 280, sig_y + 26), 'Authorized Signatory', font=_font(11), fill=MUTED)

    # Output to PDF bytes
    buf = io.BytesIO()
    img.save(buf, format='PDF', resolution=150.0)
    return buf.getvalue()
