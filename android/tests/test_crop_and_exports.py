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
