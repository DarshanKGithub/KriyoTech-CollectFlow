from datetime import date
from decimal import Decimal
from http import HTTPStatus

import pytest
from rest_framework.test import APIClient

from accounts.models import BranchMembership, Membership, User
from procurement.models import GRN, PurchaseOrder, PurchaseOrderLine
from tenants.models import Branch, Tenant
from vendors.models import Vendor


@pytest.mark.django_db
def test_purchase_order_branch_scoping_and_isolation():
    tenant = Tenant.objects.create(name='Logistics Corp', workspace_key='logistics-corp')
    branch_north = Branch.objects.create(
        tenant=tenant, name='North Depot', code='north-depot', active=True, is_default=False
    )
    branch_south = Branch.objects.create(
        tenant=tenant, name='South Depot', code='south-depot', active=True, is_default=False
    )

    owner = User.objects.create_user(username='po-owner', email='owner@logistics.test')
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER', branch_scope_enabled=False)

    user_north = User.objects.create_user(username='po-north', email='north@logistics.test')
    mem_north = Membership.objects.create(tenant=tenant, user=user_north, role='PURCHASE', branch_scope_enabled=True)
    BranchMembership.objects.create(membership=mem_north, branch=branch_north, is_active=True)

    user_south = User.objects.create_user(username='po-south', email='south@logistics.test')
    mem_south = Membership.objects.create(tenant=tenant, user=user_south, role='PURCHASE', branch_scope_enabled=True)
    BranchMembership.objects.create(membership=mem_south, branch=branch_south, is_active=True)

    other_tenant = Tenant.objects.create(name='Rival Logistics', workspace_key='rival-logistics')
    other_branch = Branch.objects.create(tenant=other_tenant, name='Rival Branch', code='rival-branch')

    vendor = Vendor.objects.create(tenant=tenant, name='Tyre Supplier Ltd', gstin='29AAAAA0000A1Z5')

    client_north = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client_north.force_authenticate(user=user_north)

    # 1. User North creates PO for North Depot -> succeeds
    payload_north = {
        'vendor_id': str(vendor.id),
        'number': 'PO-NORTH-001',
        'order_date': '2026-11-15',
        'branch_id': str(branch_north.id),
        'lines': [
            {
                'description': 'Commercial Radial Tyres',
                'item_code': 'TYRE-001',
                'quantity': 10,
                'rate': 15000,
                'gst_rate': 18,
                'uom': 'PCS',
            }
        ],
    }
    resp = client_north.post('/api/v1/purchase-orders', payload_north, format='json')
    assert resp.status_code == HTTPStatus.CREATED, resp.data
    po_north_id = resp.data['id']
    assert resp.data['branch_id'] == str(branch_north.id)
    assert resp.data['branch_code'] == 'north-depot'

    # 2. User North attempts to create PO for South Depot -> rejected 403
    payload_south_forbidden = {
        'vendor_id': str(vendor.id),
        'number': 'PO-FORBIDDEN-001',
        'order_date': '2026-11-15',
        'branch_id': str(branch_south.id),
        'lines': [{'description': 'Spare Parts', 'quantity': 1, 'rate': 100}],
    }
    resp_forbidden = client_north.post('/api/v1/purchase-orders', payload_south_forbidden, format='json')
    assert resp_forbidden.status_code == HTTPStatus.FORBIDDEN
    assert not PurchaseOrder.objects.filter(number='PO-FORBIDDEN-001').exists()

    # 3. Cross-tenant branch injection attempt -> rejected 404
    payload_cross_tenant = {
        'vendor_id': str(vendor.id),
        'number': 'PO-CROSS-001',
        'order_date': '2026-11-15',
        'branch_id': str(other_branch.id),
        'lines': [{'description': 'Spare Parts', 'quantity': 1, 'rate': 100}],
    }
    resp_cross = client_north.post('/api/v1/purchase-orders', payload_cross_tenant, format='json')
    assert resp_cross.status_code == HTTPStatus.NOT_FOUND

    # 4. User North lists POs -> sees only PO-NORTH-001
    list_north = client_north.get('/api/v1/purchase-orders')
    assert list_north.status_code == HTTPStatus.OK
    assert len(list_north.data) == 1
    assert list_north.data[0]['number'] == 'PO-NORTH-001'

    # 5. User South lists POs -> sees 0 POs
    client_south = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client_south.force_authenticate(user=user_south)
    list_south = client_south.get('/api/v1/purchase-orders')
    assert list_south.status_code == HTTPStatus.OK
    assert len(list_south.data) == 0

    # 6. User South creates PO for South Depot
    payload_south = {
        'vendor_id': str(vendor.id),
        'number': 'PO-SOUTH-001',
        'order_date': '2026-11-15',
        'branch_id': str(branch_south.id),
        'lines': [
            {
                'description': 'Engine Oil 15W40',
                'item_code': 'OIL-15W40',
                'quantity': 50,
                'rate': 450,
                'gst_rate': 18,
                'uom': 'L',
            }
        ],
    }
    resp_s = client_south.post('/api/v1/purchase-orders', payload_south, format='json')
    assert resp_s.status_code == HTTPStatus.CREATED
    po_south_id = resp_s.data['id']

    # 7. User North tries to access User South's PO -> rejected 403
    resp_unauthorized_patch = client_north.patch(
        '/api/v1/purchase-orders',
        {'purchase_order_id': po_south_id, 'action': 'submit'},
        format='json',
    )
    assert resp_unauthorized_patch.status_code == HTTPStatus.FORBIDDEN

    # 8. Corporate owner (unscoped) lists POs -> sees both branches
    client_owner = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client_owner.force_authenticate(user=owner)
    list_owner = client_owner.get('/api/v1/purchase-orders')
    assert list_owner.status_code == HTTPStatus.OK
    assert len(list_owner.data) == 2

    # 9. Corporate owner filters by branch_id=north
    list_filtered = client_owner.get(f'/api/v1/purchase-orders?branch_id={branch_north.id}')
    assert list_filtered.status_code == HTTPStatus.OK
    assert len(list_filtered.data) == 1
    assert list_filtered.data[0]['number'] == 'PO-NORTH-001'


@pytest.mark.django_db
def test_purchase_order_detail_and_print_view():
    tenant = Tenant.objects.create(name='TransFleet Express', workspace_key='transfleet-express')
    branch = Branch.objects.create(tenant=tenant, name='Central Hub', code='central-hub', active=True, is_default=False)
    vendor = Vendor.objects.create(tenant=tenant, name='Metro Spares Hub', gstin='27AABCM1234D1Z8')

    owner = User.objects.create_user(
        username='fleet-owner', email='owner@transfleet.test', first_name='Asha', last_name='Sharma'
    )
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER', branch_scope_enabled=False)

    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(user=owner)

    # Create PO with multiple lines
    po_res = client.post(
        '/api/v1/purchase-orders',
        {
            'vendor_id': str(vendor.id),
            'number': 'PO-EXP-8899',
            'order_date': '2026-11-10',
            'branch_id': str(branch.id),
            'lines': [
                {
                    'description': 'Brake Drums',
                    'item_code': 'BD-01',
                    'quantity': 4,
                    'rate': 5000,
                    'gst_rate': 18,
                    'uom': 'PCS',
                },
                {
                    'description': 'Brake Liners',
                    'item_code': 'BL-02',
                    'quantity': 8,
                    'rate': 1200,
                    'gst_rate': 18,
                    'uom': 'SET',
                },
            ],
        },
        format='json',
    )
    assert po_res.status_code == HTTPStatus.CREATED
    po_id = po_res.data['id']

    # Submit and approve
    sub_res = client.patch('/api/v1/purchase-orders', {'purchase_order_id': po_id, 'action': 'submit'}, format='json')
    assert sub_res.status_code == HTTPStatus.OK
    app_res = client.patch('/api/v1/purchase-orders', {'purchase_order_id': po_id, 'action': 'approve'}, format='json')
    assert app_res.status_code == HTTPStatus.OK

    # 1. Test PODetail endpoint
    detail = client.get(f'/api/v1/purchase-orders/{po_id}')
    assert detail.status_code == HTTPStatus.OK
    data = detail.data
    assert data['number'] == 'PO-EXP-8899'
    assert data['status'] == 'APPROVED'
    assert data['approved_by'] == 'Asha Sharma'
    assert data['branch']['name'] == 'Central Hub'
    assert data['branch']['code'] == 'central-hub'
    assert data['vendor']['name'] == 'Metro Spares Hub'
    assert data['vendor']['gstin'] == '27AABCM1234D1Z8'
    assert len(data['lines']) == 2
    # Taxable totals: (4 * 5000) + (8 * 1200) = 20000 + 9600 = 29600
    assert Decimal(data['totals']['total_taxable_value']) == Decimal('29600.00')
    # GST total (18% of 29600) = 5328.00
    assert Decimal(data['totals']['total_gst']) == Decimal('5328.00')
    assert Decimal(data['totals']['grand_total']) == Decimal('34928.00')

    # 2. Test POPrintView endpoint
    print_view = client.get(f'/api/v1/purchase-orders/{po_id}/print')
    assert print_view.status_code == HTTPStatus.OK
    assert 'text/html' in print_view['Content-Type']
    content = print_view.content.decode('utf-8')
    assert 'PO-EXP-8899' in content
    assert 'TransFleet Express' in content
    assert 'Central Hub' in content
    assert 'Metro Spares Hub' in content
    assert 'Brake Drums' in content
    assert '₹34,928.00' in content
    assert 'window.print()' in content


@pytest.mark.django_db
def test_grn_inherits_purchase_order_branch():
    tenant = Tenant.objects.create(name='Apex Transport', workspace_key='apex-transport')
    branch_mumbai = Branch.objects.create(tenant=tenant, name='Mumbai Hub', code='mumbai-hub')
    vendor = Vendor.objects.create(tenant=tenant, name='Fasteners Co')
    owner = User.objects.create_user(username='apex-owner', email='owner@apex.test')
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER')

    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(user=owner)

    po_res = client.post(
        '/api/v1/purchase-orders',
        {
            'vendor_id': str(vendor.id),
            'number': 'PO-APEX-01',
            'branch_id': str(branch_mumbai.id),
            'lines': [{'description': 'Nut Bolt Set', 'quantity': 100, 'rate': 50}],
        },
        format='json',
    )
    po_id = po_res.data['id']
    po = PurchaseOrder.objects.get(id=po_id)
    po.status = PurchaseOrder.Status.APPROVED
    po.save()

    po_line = po.lines.first()
    grn_res = client.post(
        '/api/v1/grns',
        {
            'purchase_order_id': str(po.id),
            'number': 'GRN-APEX-01',
            'lines': [{'purchase_order_line_id': str(po_line.id), 'quantity_received': 50}],
        },
        format='json',
    )
    assert grn_res.status_code == HTTPStatus.CREATED

    grn = GRN.objects.get(id=grn_res.data['id'])
    assert grn.branch_id == branch_mumbai.id


@pytest.mark.django_db
def test_grn_branch_scoping_and_isolation():
    tenant = Tenant.objects.create(name='Delta Logistics', workspace_key='delta-logistics')
    branch_delhi = Branch.objects.create(
        tenant=tenant, name='Delhi Depot', code='delhi-depot', active=True, is_default=False
    )
    branch_jaipur = Branch.objects.create(
        tenant=tenant, name='Jaipur Depot', code='jaipur-depot', active=True, is_default=False
    )

    owner = User.objects.create_user(username='delta-owner', email='owner@delta.test')
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER', branch_scope_enabled=False)

    user_delhi = User.objects.create_user(username='store-delhi', email='delhi@delta.test')
    mem_delhi = Membership.objects.create(tenant=tenant, user=user_delhi, role='STORE', branch_scope_enabled=True)
    BranchMembership.objects.create(membership=mem_delhi, branch=branch_delhi, is_active=True)

    user_jaipur = User.objects.create_user(username='store-jaipur', email='jaipur@delta.test')
    mem_jaipur = Membership.objects.create(tenant=tenant, user=user_jaipur, role='STORE', branch_scope_enabled=True)
    BranchMembership.objects.create(membership=mem_jaipur, branch=branch_jaipur, is_active=True)

    vendor = Vendor.objects.create(tenant=tenant, name='Lubricants India Ltd', gstin='07AABCL1234E1Z1')

    # Create approved PO for Delhi
    po_delhi = PurchaseOrder.objects.create(
        tenant=tenant,
        branch=branch_delhi,
        vendor=vendor,
        number='PO-DELHI-901',
        status=PurchaseOrder.Status.APPROVED,
        order_date=date(2026, 11, 10),
    )
    po_delhi_line = PurchaseOrderLine.objects.create(
        tenant=tenant,
        purchase_order=po_delhi,
        line_no=1,
        description='Coolant 5L',
        quantity=Decimal('20.00'),
        rate=Decimal('600.00'),
        gst_rate=Decimal('18.00'),
    )

    # Create approved PO for Jaipur
    po_jaipur = PurchaseOrder.objects.create(
        tenant=tenant,
        branch=branch_jaipur,
        vendor=vendor,
        number='PO-JAIPUR-902',
        status=PurchaseOrder.Status.APPROVED,
        order_date=date(2026, 11, 10),
    )
    po_jaipur_line = PurchaseOrderLine.objects.create(
        tenant=tenant,
        purchase_order=po_jaipur,
        line_no=1,
        description='Hydraulic Fluid',
        quantity=Decimal('10.00'),
        rate=Decimal('1200.00'),
        gst_rate=Decimal('18.00'),
    )

    client_delhi = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client_delhi.force_authenticate(user=user_delhi)

    # 1. Delhi store keeper creates GRN for Delhi PO -> succeeds
    payload_delhi = {
        'purchase_order_id': str(po_delhi.id),
        'number': 'GRN-DELHI-001',
        'received_at': '2026-11-12',
        'lines': [{'purchase_order_line_id': str(po_delhi_line.id), 'quantity_received': 15}],
    }
    resp_delhi = client_delhi.post('/api/v1/grns', payload_delhi, format='json')
    assert resp_delhi.status_code == HTTPStatus.CREATED, resp_delhi.data
    assert resp_delhi.data['branch_code'] == 'delhi-depot'
    grn_delhi_id = resp_delhi.data['id']

    # 2. Delhi store keeper attempts to create GRN for Jaipur PO -> rejected 403
    payload_jaipur_forbidden = {
        'purchase_order_id': str(po_jaipur.id),
        'number': 'GRN-JAIPUR-FORBIDDEN',
        'received_at': '2026-11-12',
        'lines': [{'purchase_order_line_id': str(po_jaipur_line.id), 'quantity_received': 5}],
    }
    resp_forbidden = client_delhi.post('/api/v1/grns', payload_jaipur_forbidden, format='json')
    assert resp_forbidden.status_code == HTTPStatus.FORBIDDEN
    assert not GRN.objects.filter(number='GRN-JAIPUR-FORBIDDEN').exists()

    # 3. Delhi store keeper lists GRNs -> sees only Delhi GRN
    list_delhi = client_delhi.get('/api/v1/grns')
    assert list_delhi.status_code == HTTPStatus.OK
    assert len(list_delhi.data) == 1
    assert list_delhi.data[0]['number'] == 'GRN-DELHI-001'
    assert list_delhi.data[0]['branch_name'] == 'Delhi Depot'

    # 4. Jaipur store keeper lists GRNs -> sees 0 GRNs
    client_jaipur = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client_jaipur.force_authenticate(user=user_jaipur)
    list_jaipur = client_jaipur.get('/api/v1/grns')
    assert list_jaipur.status_code == HTTPStatus.OK
    assert len(list_jaipur.data) == 0

    # 5. Jaipur store keeper tries to update Delhi GRN quality status -> rejected 403
    patch_forbidden = client_jaipur.patch(
        '/api/v1/grns',
        {
            'grn_id': grn_delhi_id,
            'quality_status': 'ACCEPTED',
        },
        format='json',
    )
    assert patch_forbidden.status_code == HTTPStatus.FORBIDDEN

    # 6. Corporate owner lists GRNs -> sees all
    client_owner = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client_owner.force_authenticate(user=owner)
    list_owner = client_owner.get('/api/v1/grns')
    assert list_owner.status_code == HTTPStatus.OK
    assert len(list_owner.data) == 1


@pytest.mark.django_db
def test_grn_detail_and_print_view():
    tenant = Tenant.objects.create(name='Bharat Freight Line', workspace_key='bharat-freight')
    branch = Branch.objects.create(tenant=tenant, name='Nagpur Hub', code='nagpur-hub', active=True, is_default=False)
    vendor = Vendor.objects.create(tenant=tenant, name='Premier Radiators Pvt Ltd', gstin='27AAACP9999R1ZZ')

    owner = User.objects.create_user(username='bharat-owner', email='owner@bharat.test')
    Membership.objects.create(tenant=tenant, user=owner, role='OWNER', branch_scope_enabled=False)

    po = PurchaseOrder.objects.create(
        tenant=tenant,
        branch=branch,
        vendor=vendor,
        number='PO-RAD-440',
        status=PurchaseOrder.Status.APPROVED,
        order_date=date(2026, 11, 8),
    )
    po_line_1 = PurchaseOrderLine.objects.create(
        tenant=tenant,
        purchase_order=po,
        line_no=1,
        description='Heavy Duty Radiator',
        item_code='RAD-HD-01',
        uom='NOS',
        quantity=Decimal('5.00'),
        rate=Decimal('12000.00'),
        gst_rate=Decimal('18.00'),
    )
    po_line_2 = PurchaseOrderLine.objects.create(
        tenant=tenant,
        purchase_order=po,
        line_no=2,
        description='Radiator Hose Kit',
        item_code='HOSE-02',
        uom='SET',
        quantity=Decimal('10.00'),
        rate=Decimal('1500.00'),
        gst_rate=Decimal('18.00'),
    )

    client = APIClient(HTTP_X_WORKSPACE=tenant.workspace_key)
    client.force_authenticate(user=owner)

    # 1. Create GRN
    grn_create = client.post(
        '/api/v1/grns',
        {
            'purchase_order_id': str(po.id),
            'number': 'GRN-NAG-7711',
            'received_at': '2026-11-12',
            'lines': [
                {'purchase_order_line_id': str(po_line_1.id), 'quantity_received': 5},
                {'purchase_order_line_id': str(po_line_2.id), 'quantity_received': 8},
            ],
        },
        format='json',
    )
    assert grn_create.status_code == HTTPStatus.CREATED
    grn_id = grn_create.data['id']

    # 2. Update quality status and note
    patch_res = client.patch(
        '/api/v1/grns',
        {
            'grn_id': grn_id,
            'quality_status': 'ACCEPTED',
            'quality_note': 'Hydrostatic pressure and leakage test passed 100%.',
        },
        format='json',
    )
    assert patch_res.status_code == HTTPStatus.OK
    assert patch_res.data['quality_status'] == 'ACCEPTED'

    # 3. Test GRNDetail endpoint
    detail = client.get(f'/api/v1/grns/{grn_id}')
    assert detail.status_code == HTTPStatus.OK
    data = detail.data
    assert data['number'] == 'GRN-NAG-7711'
    assert data['quality_status'] == 'ACCEPTED'
    assert data['quality_note'] == 'Hydrostatic pressure and leakage test passed 100%.'
    assert data['branch']['name'] == 'Nagpur Hub'
    assert data['vendor']['name'] == 'Premier Radiators Pvt Ltd'
    assert data['purchase_order']['number'] == 'PO-RAD-440'
    assert len(data['lines']) == 2
    # Line 1: 5 * 12000 = 60000 taxable; Line 2: 8 * 1500 = 12000 taxable. Total taxable = 72000
    assert Decimal(data['totals']['total_taxable_value']) == Decimal('72000.00')
    # Total estimated with 18% GST: 72000 * 1.18 = 84960.00
    assert Decimal(data['totals']['total_estimated_value']) == Decimal('84960.00')

    # 4. Test GRNPrintView endpoint
    print_res = client.get(f'/api/v1/grns/{grn_id}/print')
    assert print_res.status_code == HTTPStatus.OK
    assert 'text/html' in print_res['Content-Type']
    content = print_res.content.decode('utf-8')
    assert 'GRN-NAG-7711' in content
    assert 'Bharat Freight Line' in content
    assert 'Nagpur Hub' in content
    assert 'Premier Radiators Pvt Ltd' in content
    assert 'PO-RAD-440' in content
    assert 'Heavy Duty Radiator' in content
    assert 'Hydrostatic pressure and leakage test passed 100%.' in content
    assert 'window.print()' in content
    assert 'Warehouse Inward &amp; Inspection Slip' in content or 'Warehouse Inward & Inspection Slip' in content
