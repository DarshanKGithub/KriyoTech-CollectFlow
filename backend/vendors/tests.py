import base64
import io
import json
from types import SimpleNamespace

import pytest
from django.test import override_settings
from PIL import Image
from reportlab.pdfgen.canvas import Canvas

from vendors.services import ManualExtractionProvider, NvidiaExtractionProvider, get_extraction_provider


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return json.dumps(self.body).encode()


class FakeDocumentFile:
    def __init__(self, data=b'invalid PDF'):
        self.data = data

    def open(self, _mode):
        return io.BytesIO(self.data)


@override_settings(
    EXTRACTION_PROVIDER='nvidia', NVIDIA_API_KEY='unit-test-key', NVIDIA_EXTRACTION_MODEL='nvidia-test-vision-model'
)
def test_nvidia_extraction_sends_document_and_returns_review_draft(monkeypatch):
    provider_text = json.dumps(
        {
            'fields': {
                'supplier_name': 'Northwind',
                'invoice_number': 'NW-42',
                'invoice_total': '118.00',
                'made_up_field': 'ignored',
            },
            'lines': [{'description': 'Consulting', 'taxable_value': '100.00', 'untrusted': 'ignored'}],
            'confidence': {'supplier_name': 0.91, 'invoice_total': 0.8, 'missing_field': 0.99},
            'warnings': ['Please confirm the supplier details'],
        }
    )
    captured = {}

    def fake_urlopen(request, timeout):
        captured['url'] = request.full_url
        captured['headers'] = request.headers
        captured['payload'] = json.loads(request.data.decode())
        captured['timeout'] = timeout
        return FakeResponse({'choices': [{'message': {'content': provider_text}}]})

    monkeypatch.setattr('vendors.services.urllib.request.urlopen', fake_urlopen)
    pdf = io.BytesIO()
    canvas = Canvas(pdf)
    canvas.drawString(100, 700, 'Synthetic invoice NW-42')
    canvas.showPage()
    canvas.drawString(100, 600, 'Synthetic invoice total 118.00')
    canvas.save()
    document = SimpleNamespace(media_type='application/pdf', file=FakeDocumentFile(pdf.getvalue()))
    output = NvidiaExtractionProvider().extract(document)

    assert 'integrate.api.nvidia.com/v1/chat/completions' in captured['url']
    assert captured['headers']['Authorization'] == 'Bearer unit-test-key'
    assert captured['payload']['model'] == 'nvidia-test-vision-model'
    pages = captured['payload']['messages'][0]['content'][1:]
    assert len(pages) == 2
    for page in pages:
        prefix, encoded = page['image_url']['url'].split(',', 1)
        assert prefix == 'data:image/jpeg;base64'
        with Image.open(io.BytesIO(base64.b64decode(encoded))) as image:
            assert image.format == 'JPEG'
            image.verify()
    assert output['fields'] == {'supplier_name': 'Northwind', 'invoice_number': 'NW-42', 'invoice_total': '118.00'}
    assert output['confidence'] == {'supplier_name': 0.91, 'invoice_total': 0.8}
    assert output['lines'] == [{'description': 'Consulting', 'taxable_value': '100.00'}]
    assert output['warnings'] == ['Please confirm the supplier details']
    assert get_extraction_provider().__class__ is NvidiaExtractionProvider


@override_settings(EXTRACTION_PROVIDER='nvidia', NVIDIA_API_KEY='')
def test_nvidia_missing_key_fails_with_manual_entry_guidance():
    document = SimpleNamespace(media_type='application/pdf', file=FakeDocumentFile())
    with pytest.raises(RuntimeError, match='enter invoice fields manually'):
        NvidiaExtractionProvider().extract(document)


@override_settings(NVIDIA_API_KEY='unit-test-key')
def test_invalid_pdf_fails_before_contacting_provider(monkeypatch):
    def unexpected_request(*_args, **_kwargs):
        pytest.fail('Invalid PDF must stay local')

    monkeypatch.setattr('vendors.services.urllib.request.urlopen', unexpected_request)
    document = SimpleNamespace(media_type='application/pdf', file=FakeDocumentFile())
    with pytest.raises(RuntimeError, match='Could not render the PDF'):
        NvidiaExtractionProvider().extract(document)


@override_settings(EXTRACTION_PROVIDER='manual')
def test_manual_extraction_provider_stays_available_as_fallback():
    assert isinstance(get_extraction_provider(), ManualExtractionProvider)
    assert get_extraction_provider().extract(None)['warnings'] == ['Manual review required']
