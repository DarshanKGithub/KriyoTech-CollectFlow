from datetime import date, timedelta
from decimal import Decimal
from http import HTTPStatus

import pytest
from django.utils import timezone
from rest_framework.test import APIClient

from accounts.models import Membership, User
from audit.models import AuditLog
from tenants.models import Tenant

from .fastag import FastagSyncService, parse_fastag_statement_csv, parse_fuel_statement_csv
from .models import (
    FleetCustomer,
    FleetDriver,
    FleetTollTransaction,
    FleetTrip,
    FleetVehicle,
    TransportCreditNote,
    TransportInvoice,
    TransportOrder,
    TripExpenseLine,
)


def setup_fleet_env():
    tenant = Tenant.objects.create(name='Fastag WS', workspace_key='fastag-ws')
    user = User.objects.create_user(username='finance@fastag.test', email='finance@fastag.test', password='pass')
    Membership.objects.create(tenant=tenant, user=user, role=Membership.Role.FINANCE)
    customer = FleetCustomer.objects.create(tenant=tenant, name='Reliance Logistics')
    order = TransportOrder.objects.create(
        tenant=tenant,
        customer=customer,
        order_number='ORD-FT-1',
        origin='Pune',
        destination='Mumbai',
        agreed_amount=Decimal('25000.00'),
    )
    driver = FleetDriver.objects.create(tenant=tenant, name='Ramesh Kumar')
    vehicle = FleetVehicle.objects.create(
        tenant=tenant, registration_number='MH12XY9999', normalized_registration='MH12XY9999'
    )
    trip = FleetTrip.objects.create(
        tenant=tenant,
        trip_number='TRIP-FT-1',
        transport_order=order,
        driver=driver,
        vehicle=vehicle,
        starts_at=timezone.now() - timedelta(hours=5),
        delivery_at=timezone.now() + timedelta(hours=5),
    )
    return tenant, user, customer, order, vehicle, trip


@pytest.mark.django_db
def test_fastag_sync_auto_matches_active_trip_and_creates_expense():
    tenant, user, customer, order, vehicle, trip = setup_fleet_env()

    # Ingest a toll transaction for this vehicle within the trip window
    tx_time = timezone.now() - timedelta(hours=2)
    tx, created = FastagSyncService.record_toll_transaction(
        tenant=tenant,
        vehicle=vehicle,
        toll_plaza='Khed Shivapur Plaza',
        transaction_id='NETC-TX-10001',
        transaction_time=tx_time,
        amount=Decimal('110.00'),
        actor=user,
    )

    assert created is True
    assert tx.match_status == FleetTollTransaction.MatchStatus.MATCHED
    assert tx.trip == trip
    assert tx.expense_line is not None
    assert tx.expense_line.amount == Decimal('110.00')
    assert tx.expense_line.category == TripExpenseLine.Category.TOLL
    assert AuditLog.objects.filter(tenant=tenant, action='FLEET_FASTAG_TOLL_MATCHED').count() == 1


@pytest.mark.django_db
def test_fastag_statement_csv_import():
    tenant, user, customer, order, vehicle, trip = setup_fleet_env()

    csv_data = f"""Vehicle Number,Toll Plaza,Date Time,Amount,Reference ID
MH12XY9999,Talegaon Toll Plaza,{(timezone.now() - timedelta(hours=3)).strftime('%Y-%m-%d %H:%M:%S')},185.00,TX-CSV-991
MH12XY9999,Khalapur Plaza,{(timezone.now() - timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')},320.00,TX-CSV-992
"""

    result = parse_fastag_statement_csv(csv_data, tenant=tenant, actor=user)
    assert result['imported'] == 2
    assert result['matched'] == 2
    assert FleetTollTransaction.objects.filter(tenant=tenant).count() == 2
    assert TripExpenseLine.objects.filter(trip=trip, category=TripExpenseLine.Category.TOLL).count() == 2


@pytest.mark.django_db
def test_fuel_statement_csv_import():
    tenant, user, customer, order, vehicle, trip = setup_fleet_env()

    csv_data = f"""Vehicle,Date,Station,Litres,Amount,Odometer
MH12XY9999,{date.today().isoformat()},IOCL Express Highway,50.5,4800.00,54210
"""
    result = parse_fuel_statement_csv(csv_data, tenant=tenant, actor=user)
    assert result['imported'] == 1
    expense = TripExpenseLine.objects.filter(trip=trip, category=TripExpenseLine.Category.FUEL).first()
    assert expense is not None
    assert expense.amount == Decimal('4800.00')
    assert expense.quantity_litres == Decimal('50.50')


@pytest.mark.django_db
def test_customer_invoice_pdf_and_credit_notes():
    tenant, user, customer, order, vehicle, trip = setup_fleet_env()

    invoice = TransportInvoice.objects.create(
        tenant=tenant,
        customer=customer,
        order=order,
        trip=trip,
        invoice_number='INV-2026-0001',
        invoice_date=date.today(),
        amount=Decimal('25000.00'),
        taxable_amount=Decimal('23809.52'),
        cgst_amount=Decimal('595.24'),
        sgst_amount=Decimal('595.24'),
        status=TransportInvoice.Status.ISSUED,
    )

    client = APIClient()
    client.force_authenticate(user=user)
    client.credentials(HTTP_X_WORKSPACE=tenant.workspace_key)

    # 1. Download PDF
    pdf_res = client.get(f'/api/v1/fleet/customer-invoices/{invoice.id}/pdf')
    assert pdf_res.status_code == HTTPStatus.OK
    assert pdf_res['Content-Type'] == 'application/pdf'
    assert pdf_res.content.startswith(b'%PDF')

    # 2. Issue a Credit Note (e.g. shortage deduction)
    cn_res = client.post(
        f'/api/v1/fleet/customer-invoices/{invoice.id}/credit-notes',
        {'amount': '2000.00', 'reason': 'Shortage claim approved for missing carton.'},
        format='json',
    )
    assert cn_res.status_code == HTTPStatus.CREATED, cn_res.data
    assert cn_res.data['credit_notes_total'] == '2000.00'
    assert cn_res.data['outstanding_amount'] == '23000.00'
    assert TransportCreditNote.objects.filter(invoice=invoice).count() == 1
    assert AuditLog.objects.filter(tenant=tenant, action='CUSTOMER_INVOICE_CREDIT_NOTE_ISSUED').count() == 1

    # 3. List Credit Notes
    list_res = client.get(f'/api/v1/fleet/customer-invoices/{invoice.id}/credit-notes')
    assert list_res.status_code == HTTPStatus.OK
    assert len(list_res.data) == 1
    assert list_res.data[0]['amount'] == '2000.00'
