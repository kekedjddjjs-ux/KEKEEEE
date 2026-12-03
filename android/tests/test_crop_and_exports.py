import io
import os
import tempfile

os.environ['COPITO_DATA_DIR'] = tempfile.mkdtemp(prefix='copito-test-')
os.environ['COPITO_TOKEN'] = 'test-secret'

from fastapi.testclient import TestClient
from PIL import Image
from copito.app import app

client = TestClient(app, headers={'X-Copito-Session': 'test-secret'})


def upload_image():
    image = Image.new('RGB', (100, 50), 'red')
    image.paste('blue', (50, 0, 100, 50))
    output = io.BytesIO()
    image.save(output, format='PNG')
    response = client.post('/api/documents', files={'file': ('imagen.png', output.getvalue(), 'image/png')})
    assert response.status_code == 201, response.text
    return response.json()


def test_crop_preserves_original_and_restores_it():
    doc = upload_image()
    path = f"/api/documents/{doc['id']}"
    original = client.get(path + '/original').content
    response = client.post(path + '/crop', json={'left': .5, 'top': 0, 'right': 1, 'bottom': 1})
    assert response.status_code == 200, response.text
    cropped = response.json()
    assert (cropped['width'], cropped['height'], cropped['cropped']) == (50, 50, True)
    image = Image.open(io.BytesIO(client.get(cropped['preview_url']).content))
    assert image.getpixel((0, 0))[:3] == (0, 0, 255)
    assert client.get(path + '/original').content == original
    for fmt in ('pdf', 'png', 'docx'):
        response = client.get(path + '/export/' + fmt)
        assert response.status_code == 200, (fmt, response.text)
        assert response.content
    restored = client.post(path + '/restore').json()
    assert (restored['width'], restored['height'], restored['cropped']) == (100, 50, False)
    assert client.get(restored['preview_url']).content == original


def test_invalid_crop_keeps_image_and_session_is_required():
    doc = upload_image()
    path = f"/api/documents/{doc['id']}"
    before = client.get(doc['preview_url']).content
    for crop in ({'left': .9, 'top': 0, 'right': .1, 'bottom': 1}, {'left': -1, 'top': 0, 'right': 1, 'bottom': 1}):
        assert client.post(path + '/crop', json=crop).status_code == 422
    assert client.get(doc['preview_url']).content == before
    assert TestClient(app).get('/api/documents').status_code == 403


def test_adjust_resize_jpeg_and_restore():
    doc = upload_image()
    path = f"/api/documents/{doc['id']}"
    adjusted = client.post(path + '/adjust', json={'brightness': 1, 'contrast': 1, 'saturation': 0, 'max_width': 40})
    assert adjusted.status_code == 200, adjusted.text
    assert (adjusted.json()['width'], adjusted.json()['height']) == (40, 20)
    jpeg = client.get(path + '/image.jpg?dpi=300')
    assert jpeg.status_code == 200
    image = Image.open(io.BytesIO(jpeg.content))
    assert image.format == 'JPEG' and image.info['dpi'] == (300, 300)
    assert image.getpixel((1, 1))[0] == image.getpixel((1, 1))[1]
    assert client.get(path + '/image.jpg?dpi=0').status_code == 422
    assert client.post(path + '/restore').json()['width'] == 100


def test_crop_adjusted_image_and_restore_original():
    doc = upload_image()
    path = f"/api/documents/{doc['id']}"
    original = client.get(path + '/original').content
    adjusted = client.post(path + '/adjust', json={'saturation': 0, 'max_width': 40}).json()
    assert (adjusted['width'], adjusted['height']) == (40, 20)
    response = client.post(path + '/crop', json={'left': .5, 'top': .25, 'right': 1, 'bottom': .75})
    assert response.status_code == 200, response.text
    cropped = response.json()
    assert (cropped['width'], cropped['height']) == (20, 10)
    image = Image.open(io.BytesIO(client.get(cropped['preview_url']).content))
    r, g, b = image.getpixel((10, 5))[:3]
    assert r == g == b
    restored = client.post(path + '/restore').json()
    assert (restored['width'], restored['height']) == (100, 50)
    assert client.get(restored['preview_url']).content == original


def test_uppercase_preview_is_reviewed_before_commit():
    doc = upload_image()
    path = f"/api/documents/{doc['id']}"
    original = client.get(doc['preview_url']).content
    line = {'text': 'hola', 'left': 5, 'top': 5, 'right': 45, 'bottom': 25}
    response = client.post(path + '/uppercase-preview', json={'lines': [line]})
    assert response.status_code == 200, response.text
    candidate = response.json()
    assert client.get(candidate['preview_url']).content != original
    assert client.get(doc['preview_url']).content == original
    accepted = client.post(path + '/recreate/accept', json={'token': candidate['token']})
    assert accepted.status_code == 200 and accepted.json()['uppercase_enabled'] == 1
    assert client.get(path + '/original').content == original
    assert client.post(path + '/restore').json()['uppercase_enabled'] == 0
    bad = dict(line, right=101)
    assert client.post(path + '/uppercase-preview', json={'lines': [bad]}).status_code == 422


def fake_ai_png():
    output = io.BytesIO()
    Image.new('RGB', (72, 96), 'green').save(output, format='PNG')
    return output.getvalue()


def test_openai_generation_and_edit_with_preview_and_restore(monkeypatch):
    import base64
    import json
    import httpx
    from copito import app as backend

    paths = []

    def provider(request):
        assert request.url.host == 'api.openai.com'
        assert request.headers['Authorization'] == 'Bearer test-image-key-123'
        paths.append(request.url.path)
        if request.url.path == '/v1/images/generations':
            data = json.loads(request.content)
            assert data['prompt'] == 'Un perro con sombrero'
            assert data['model'] == 'gpt-image-1'
        else:
            assert request.url.path == '/v1/images/edits'
            assert request.headers['Content-Type'].startswith('multipart/form-data;')
            assert b'name="image[]"; filename="referencia.png"' in request.content
            assert b'UPPERCASE PRINT LETTERS' in request.content
            assert b'Preserve the exact wording, accents' in request.content
        return httpx.Response(200, json={'data': [{'b64_json': base64.b64encode(fake_ai_png()).decode()}]})

    actual_client = httpx.Client
    monkeypatch.setattr(backend.httpx, 'Client', lambda **kw: actual_client(transport=httpx.MockTransport(provider), **kw))
    key = {'api_key': 'test-image-key-123'}
    created = client.post('/api/images/generate', json=key | {'prompt': 'Un perro con sombrero'})
    assert created.status_code == 201, created.text
    image = created.json()
    assert (image['width'], image['height'], image['copies']) == (72, 96, 1)
    assert client.get(image['preview_url']).status_code == 200
    assert client.get(f"/api/documents/{image['id']}/export/pdf").status_code == 200

    reference = upload_image()
    original = client.get(reference['preview_url']).content
    route = f"/api/documents/{reference['id']}"
    edited = client.post(route + '/openai-uppercase', json=key)
    assert edited.status_code == 200, edited.text
    assert client.get(reference['preview_url']).content == original
    candidate = edited.json()
    assert client.get(candidate['preview_url']).content != original
    applied = client.post(route + '/recreate/accept', json={'token': candidate['token']}).json()
    assert (applied['width'], applied['height']) == (72, 96)
    restored = client.post(route + '/restore').json()
    assert (restored['width'], restored['height']) == (100, 50)
    assert client.get(restored['preview_url']).content == original
    assert paths == ['/v1/images/generations', '/v1/images/edits']


def test_openai_missing_key_and_invalid_output_leave_library_unchanged(monkeypatch):
    from copito import app as backend

    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    before = client.get('/api/documents').json()
    assert client.post('/api/images/generate', json={'prompt': 'test'}).status_code == 422
    monkeypatch.setattr(backend, 'call_openai', lambda *args: b'not a PNG')
    assert client.post('/api/images/generate', json={'prompt': 'test'}).status_code == 502
    assert client.get('/api/documents').json() == before


def test_flux_submits_prompt_and_uses_only_expected_output():
    import json
    import httpx
    from copito.image_engine import generate_flux

    def provider(request):
        if request.url.path == '/prompt':
            graph = json.loads(request.content)['prompt']
            assert graph['1']['inputs']['ckpt_name'] == 'flux1-schnell-fp8.safetensors'
            assert graph['2']['inputs']['text'] == 'Montañas de Tucumán'
            return httpx.Response(200, json={'prompt_id': 'job'})
        if request.url.path == '/history/job':
            return httpx.Response(200, json={'job': {'outputs': {
                '7': {'images': [{'filename': 'result.png', 'type': 'output'}]},
            }}})
        assert request.url.path == '/view'
        assert request.url.params['filename'] == 'result.png'
        return httpx.Response(200, content=fake_ai_png())

    with httpx.Client(base_url='http://mock-comfy', transport=httpx.MockTransport(provider)) as comfy:
        output = generate_flux(comfy, 'Montañas de Tucumán')
    with Image.open(io.BytesIO(output)) as generated:
        assert generated.size == (72, 96)
