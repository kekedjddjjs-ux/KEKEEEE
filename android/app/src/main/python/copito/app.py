"""Copito IA: local document composition API and web application."""
from __future__ import annotations
import io
import json
import base64
import math
import os
import re
import sqlite3
import tempfile
import httpx
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from xml.sax.saxutils import escape

from importlib.metadata import version
try:
    import fitz
except ImportError:
    from . import android_fitz as fitz
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, ImageEnhance, ImageDraw, ImageFont
from pydantic import BaseModel, Field, SecretStr, constr
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Paragraph
from reportlab.lib.styles import ParagraphStyle
from docx import Document
from docx.shared import Mm, Pt
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT, WD_ROW_HEIGHT_RULE
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).parent
DATA = Path(os.getenv('COPITO_DATA_DIR', str(ROOT / 'data')))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / 'copito.sqlite3'
with sqlite3.connect(DB) as db:
    db.execute('''CREATE TABLE IF NOT EXISTS documents
    (id TEXT PRIMARY KEY, name TEXT, kind TEXT, source TEXT, preview TEXT,
    width INTEGER, height INTEGER, copies INTEGER DEFAULT 2, margin REAL DEFAULT 4,
    body TEXT DEFAULT '', created TEXT)''')
    columns = {row[1] for row in db.execute('PRAGMA table_info(documents)')}
    if 'orientation' not in columns:
        db.execute("ALTER TABLE documents ADD COLUMN orientation TEXT NOT NULL DEFAULT 'vertical'")
    for column, declaration in [('uppercase_preview', "TEXT NOT NULL DEFAULT ''"),
                                ('ocr_data', "TEXT NOT NULL DEFAULT ''"),
                                ('uppercase_enabled', 'INTEGER NOT NULL DEFAULT 0'), ('candidate', "TEXT NOT NULL DEFAULT ''"), ('crop_preview', "TEXT NOT NULL DEFAULT ''")]:
        if column not in columns:
            db.execute(f'ALTER TABLE documents ADD COLUMN {column} {declaration}')
app = FastAPI(title='Copito IA', version='1.3.0')

@app.middleware('http')
async def android_session(request, call_next):
    # This loopback server contains private documents. Require a per-process token.
    import hmac
    token = os.getenv('COPITO_TOKEN')
    if token:
        supplied = request.headers.get('x-copito-session') or request.cookies.get('copito_session', '')
        if not hmac.compare_digest(supplied, token):
            return Response('Acceso denegado', status_code=403)
    response = await call_next(request)
    if token and request.headers.get('x-copito-session'):
        response.set_cookie('copito_session', token, httponly=True, samesite='strict')
    return response

@app.middleware('http')
async def request_metadata(request, call_next):
    response = await call_next(request)
    if request.url.path == '/' or request.url.path.startswith('/static/'):
        response.headers['Cache-Control'] = 'no-cache'
    response.headers['X-Request-ID'] = uuid.uuid4().hex
    response.headers['X-Content-Type-Options'] = 'nosniff'
    return response


app.mount('/static', StaticFiles(directory=ROOT / 'static'), name='static')


def connection():
    db = sqlite3.connect(DB)
    db.row_factory = sqlite3.Row
    return db


def get_document(doc_id):
    with connection() as db:
        return select_document(db, doc_id)


def select_document(db, doc_id):
    row = db.execute('SELECT * FROM documents WHERE id=?', (doc_id,)).fetchone()
    if not row:
        raise HTTPException(404, 'No encontramos este documento.')
    return dict(row)


def image_path(doc):
    return doc['uppercase_preview'] if doc['uppercase_enabled'] else (doc['crop_preview'] or doc['preview'])


def public(doc):
    return {k: v for k, v in doc.items() if k not in ('source', 'preview', 'uppercase_preview', 'ocr_data', 'candidate', 'crop_preview')} | {
        'preview_url': f'/api/documents/{doc["id"]}/preview?v={Path(image_path(doc)).name}' if doc['preview'] else None, 'cropped': bool(doc['crop_preview'])}


def page_dimensions(orientation):
    return (297, 210) if orientation == 'horizontal' else (210, 297)


def layout(copies, aspect, width, height, margin):
    """Fill the printable rectangle, balancing distortion even in the last row."""
    available_w, available_h = width - 2 * margin, height - 2 * margin
    best = None
    for cols in range(1, copies + 1):
        rows = math.ceil(copies / cols)
        last = copies - (rows - 1) * cols
        cell_h = available_h / rows
        regular_ratio = (available_w / cols) / cell_h
        last_ratio = (available_w / last) / cell_h
        score = ((copies - last) * abs(math.log(regular_ratio / aspect)) +
                 last * abs(math.log(last_ratio / aspect))) / copies
        candidate = (score, rows, cols, last)
        if best is None or candidate < best:
            best = candidate
    _, rows, cols, last = best
    cell_h = available_h / rows
    boxes = []
    for row in range(rows):
        count = last if row == rows - 1 else cols
        cell_w = available_w / count
        boxes.extend((margin + col * cell_w, margin + row * cell_h, cell_w, cell_h)
                     for col in range(count))
    return boxes


class Edit(BaseModel):
    copies: int = Field(default=2, ge=1, le=200)
    margin: float = Field(default=4, ge=0, le=30)
    body: str = Field(default='', max_length=20000)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    orientation: Literal['vertical', 'horizontal'] | None = None


class Prompt(BaseModel):
    message: str = Field(max_length=2000)


@app.get('/')
def home():
    return FileResponse(ROOT / 'static/index.html')


@app.get('/api/health')
def health():
    return {'status': 'ok', 'engine': 'local', 'database': 'sqlite', 'opencv': 'Android'}


@app.get('/api/music')
def music_status():
    return {'has_mp3': (DATA / 'welcome-music.mp3').is_file()}


@app.get('/api/music/file')
def music_file():
    path = DATA / 'welcome-music.mp3'
    if not path.is_file():
        raise HTTPException(404, 'Todavía no cargaste un MP3.')
    return FileResponse(path, media_type='audio/mpeg', headers={'Cache-Control': 'no-store'})


@app.post('/api/music')
async def upload_music(file: UploadFile = File(...)):
    if Path(file.filename or '').suffix.lower() != '.mp3':
        raise HTTPException(422, 'Elegí un archivo MP3.')
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=DATA, prefix='.music-', delete=False) as temp:
            temp_path = Path(temp.name)
            size = 0
            head = b''
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > 100 * 1024 * 1024:
                    raise HTTPException(413, 'El MP3 supera los 100 MB.')
                if len(head) < 65536:
                    head = (head + chunk)[:65536]
                temp.write(chunk)
        # MP3 may start with an ID3 tag or directly with a valid MPEG audio frame.
        frame = any(head[i] == 0xff and head[i + 1] & 0xe0 == 0xe0
                    and head[i + 1] & 0x06 and head[i + 2] & 0xf0 not in (0, 0xf0)
                    for i in range(max(0, len(head) - 2)))
        if size < 4 or not (head.startswith(b'ID3') or frame):
            raise HTTPException(422, 'No pudimos leer el MP3. Probá con otro archivo.')
        temp_path.replace(DATA / 'welcome-music.mp3')
        temp_path = None
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
        await file.close()
    return {'has_mp3': True}


@app.delete('/api/music', status_code=204)
def delete_music():
    (DATA / 'welcome-music.mp3').unlink(missing_ok=True)


@app.get('/api/documents')
def documents():
    with connection() as db:
        rows = db.execute('SELECT * FROM documents ORDER BY created DESC').fetchall()
    return [public(dict(row)) for row in rows]


@app.post('/api/documents', status_code=201)
async def upload(file: UploadFile = File(...)):
    content = await file.read(20 * 1024 * 1024 + 1)
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(413, 'El archivo supera los 20 MB. Elegí uno más pequeño.')
    ident = uuid.uuid4().hex
    name = Path(file.filename or 'Documento').name[:200]
    suffix = Path(name).suffix.lower()
    source = DATA / f'{ident}.original{suffix}'
    preview = DATA / f'{ident}.preview.png'
    body = ''
    try:
        if suffix == '.pdf':
            with fitz.open(stream=content, filetype='pdf') as pdf:
                if not len(pdf) or pdf.is_encrypted:
                    raise ValueError('PDF vacío o protegido')
                page = pdf[0]
                scale = min(2, 1800 / max(page.rect.width, page.rect.height))
                pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
                img = Image.open(io.BytesIO(pix.tobytes('png'))).copy()
            kind = 'pdf'
        elif suffix in ('.docx', '.txt'):
            if suffix == '.docx':
                with zipfile.ZipFile(io.BytesIO(content)) as archive:
                    if len(archive.infolist()) > 2000 or sum(x.file_size for x in archive.infolist()) > 50 * 1024 * 1024:
                        raise ValueError('Word demasiado grande')
                doc = Document(io.BytesIO(content))
                body = '\n'.join(p.text for p in doc.paragraphs)
                for table in doc.tables:
                    body += '\n' + '\n'.join(' | '.join(c.text for c in r.cells) for r in table.rows)
            else:
                body = content.decode('utf-8-sig')
            if len(body) > 20000:
                raise ValueError('Texto demasiado largo')
            img = None
            kind = 'document'
        else:
            with Image.open(io.BytesIO(content)) as original:
                if original.width * original.height > 40_000_000:
                    raise HTTPException(422, 'La imagen supera los 40 megapíxeles. Reducí sus dimensiones e intentá de nuevo.')
                img = ImageOps.exif_transpose(original).convert('RGBA')
                img.load()
            kind = 'image'
        if img is not None:
            img.save(preview)
            width, height = img.size
        else:
            preview = None
            width, height = 800, 1100
    except HTTPException:
        raise
    except Exception as exc:
        if preview and preview.exists():
            preview.unlink()
        raise HTTPException(422, 'No se pudo leer el archivo. Usá una imagen, PDF, DOCX o TXT válido.') from exc
    source.write_bytes(content)
    with connection() as db:
        db.execute('INSERT INTO documents (id,name,kind,source,preview,width,height,copies,margin,body,created) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                   (ident, name, kind, str(source), str(preview) if preview else '', width, height,
                    2, 0, body, datetime.now(timezone.utc).isoformat()))
    return public(get_document(ident))


@app.post('/api/documents/blank', status_code=201)
def blank():
    ident = uuid.uuid4().hex
    with connection() as db:
        db.execute('INSERT INTO documents (id,name,kind,source,preview,width,height,copies,margin,body,created) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                   (ident, 'Documento sin título', 'document', '', '', 800, 1100, 1, 0,
                    'Escribí tu documento acá…', datetime.now(timezone.utc).isoformat()))
    return public(get_document(ident))


@app.get('/api/documents/{doc_id}/preview')
def preview_file(doc_id: str):
    doc = get_document(doc_id)
    if not doc['preview']:
        raise HTTPException(404)
    return FileResponse(image_path(doc), media_type='image/png', headers={'Cache-Control': 'no-cache'})


@app.get('/api/documents/{doc_id}')
def read_document(doc_id: str):
    return public(get_document(doc_id))


@app.patch('/api/documents/{doc_id}')
def edit(doc_id: str, edit: Edit):
    old = get_document(doc_id)
    with connection() as db:
        db.execute('UPDATE documents SET copies=?,margin=?,body=?,name=?,orientation=? WHERE id=?',
                   (edit.copies, edit.margin, edit.body, edit.name or old['name'],
                    edit.orientation or old['orientation'], doc_id))
    return public(get_document(doc_id))


@app.delete('/api/documents/{doc_id}', status_code=204)
def delete(doc_id: str):
    doc = get_document(doc_id)
    with connection() as db:
        db.execute('DELETE FROM documents WHERE id=?', (doc_id,))
    for key in ('source', 'preview', 'uppercase_preview', 'candidate', 'crop_preview'):
        if doc[key]:
            Path(doc[key]).unlink(missing_ok=True)
    (DATA / f'{doc_id}.ocr-base.png').unlink(missing_ok=True)


@app.post('/api/documents/{doc_id}/prompt')
def prompt(doc_id: str, prompt: Prompt):
    doc = get_document(doc_id)
    normalized = prompt.message.lower()
    words = {'una': 1, 'un': 1, 'dos': 2, 'tres': 3, 'cuatro': 4, 'cinco': 5, 'seis': 6,
             'siete': 7, 'ocho': 8, 'nueve': 9, 'diez': 10}
    match = re.search(r'\b(\d+|una|un|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez)\s*(?:copias?|veces)\b', normalized)
    horizontal = bool(re.search(r'\b(horizontal(?:es)?|apaisad[oa]s?|landscape)\b', normalized))
    vertical = bool(re.search(r'\b(vertical(?:es)?|retrato|portrait)\b', normalized))
    if horizontal and vertical:
        return {'document': public(doc), 'message': '¿Querés la hoja horizontal o vertical? Elegí una orientación.'}
    wants_uppercase = bool(re.search(r'\b(may[uú]sculas?|uppercase|imprenta)\b', normalized))
    if not match and not (horizontal or vertical or wants_uppercase):
        return {'document': public(doc), 'message': 'Podés pedirme, por ejemplo: «Hacé 3 copias en una hoja A4 horizontal».'}
    copies = (words.get(match[1]) or int(match[1])) if match else doc['copies']
    if not 1 <= copies <= 200:
        raise HTTPException(422, 'Elegí entre 1 y 200 copias por hoja para mantener el documento legible.')
    orientation = 'horizontal' if horizontal else 'vertical' if vertical else doc['orientation']
    with connection() as db:
        db.execute('UPDATE documents SET copies=?, orientation=? WHERE id=?', (copies, orientation, doc_id))
    if wants_uppercase:
        return {'document': public(get_document(doc_id)), 'action': 'uppercase',
                'message': 'Voy a reconocer el texto. Revisalo antes de aplicar las mayúsculas.'}
    return {'document': public(get_document(doc_id)),
            'message': f'¡Listo! Preparé {copies} {"copia" if copies == 1 else "copias"} en una hoja A4 {orientation}, con márgenes de {doc["margin"]:g} mm. Ya podés descargarla.'}



def paragraph(text, width, height):
    style = ParagraphStyle('body', fontName='Helvetica', fontSize=10, leading=14)
    p = Paragraph(escape(text).replace('\n', '<br/>'), style)
    w, h = p.wrap(width, height)
    if h > height:
        raise HTTPException(422, 'El texto no entra en cada copia. Reducí la cantidad de copias o el texto.')
    return p, w, h


@app.get('/api/documents/{doc_id}/export/{fmt}')
def export(doc_id: str, fmt: str):
    if fmt not in ('pdf', 'docx', 'png'):
        raise HTTPException(400, 'Formato no disponible.')
    doc = get_document(doc_id)
    doc['preview'] = image_path(doc)
    width, height = page_dimensions(doc['orientation'])
    margin = doc['margin']
    boxes = layout(doc['copies'], doc['width'] / doc['height'], width, height, margin)
    mm = 72 / 25.4
    # Text keeps its editable area inside each copy.
    for _, _, cell_w, cell_h in boxes:
        if min(cell_w, cell_h) < 1:
            raise HTTPException(422, 'No hay espacio suficiente. Reducí los márgenes o las copias.')
        if doc['body'].strip():
            paragraph(doc['body'], max(cell_w - 4, 1) * mm, max(cell_h - 6, 1) * mm)
    buffer = io.BytesIO()
    if fmt in ('pdf', 'png'):
        c = canvas.Canvas(buffer, pagesize=(width * mm, height * mm))
        c.setTitle(doc['name'])
        for x, top, cell_w, cell_h in boxes:
            y = (height - top - cell_h) * mm
            text_h = 0
            if doc['body'].strip():
                p, _, text_h = paragraph(doc['body'], cell_w * mm, cell_h * mm)
                p.drawOn(c, x * mm, y if doc['preview'] else y + cell_h * mm - text_h)
            if doc['preview']:
                available_h = cell_h * mm - (text_h + 5 if text_h else 0)
                if available_h <= 0:
                    raise HTTPException(422, 'El texto ocupa todo el espacio. Reducilo para incluir la imagen.')
                c.drawImage(ImageReader(doc['preview']), x * mm, y + (text_h + 5 if text_h else 0),
                            width=cell_w * mm, height=available_h, preserveAspectRatio=False, mask='auto')
        c.showPage()
        c.save()
        mime = 'application/pdf'
        if fmt == 'png':
            with fitz.open(stream=buffer.getvalue(), filetype='pdf') as pdf:
                output = pdf[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False).tobytes('png')
            mime = 'image/png'
        else:
            output = buffer.getvalue()
    else:
        word = Document()
        word.styles['Normal'].font.name = 'Arial'
        word.styles['Normal'].font.size = Pt(10)
        word.styles['Normal'].paragraph_format.line_spacing = Pt(14)
        sec = word.sections[0]
        sec.orientation = WD_ORIENT.LANDSCAPE if doc['orientation'] == 'horizontal' else WD_ORIENT.PORTRAIT
        sec.page_width, sec.page_height = Mm(width), Mm(height)
        sec.top_margin = sec.bottom_margin = Mm(margin)
        sec.left_margin = sec.right_margin = Mm(margin)
        if doc['preview'] and not doc['body'].strip():
            # Floating pictures use page coordinates, so Word can fill every edge
            # without adding a blank page or changing the original image.
            p = word.add_paragraph()
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = Pt(1)
            for x, top, cell_w, cell_h in boxes:
                inline = p.add_run().add_picture(doc['preview'], width=Mm(cell_w), height=Mm(cell_h))._inline
                anchor = OxmlElement('wp:anchor')
                for key, value in {'distT':'0','distB':'0','distL':'0','distR':'0','simplePos':'0',
                                   'relativeHeight':'0','behindDoc':'0','locked':'0','layoutInCell':'1',
                                   'allowOverlap':'1'}.items():
                    anchor.set(key, value)
                simple = OxmlElement('wp:simplePos'); simple.set('x','0'); simple.set('y','0'); anchor.append(simple)
                for axis, coordinate in [('H', x), ('V', top)]:
                    position = OxmlElement('wp:position' + axis); position.set('relativeFrom', 'page')
                    offset = OxmlElement('wp:posOffset'); offset.text = str(int(Mm(coordinate)))
                    position.append(offset); anchor.append(position)
                anchor.append(inline.find(qn('wp:extent')))
                effect = OxmlElement('wp:effectExtent')
                for side in ('l','t','r','b'): effect.set(side, '0')
                anchor.append(effect)
                anchor.append(OxmlElement('wp:wrapNone'))
                for tag in ('wp:docPr', 'wp:cNvGraphicFramePr', 'a:graphic'):
                    child = inline.find(qn(tag))
                    if child is not None: anchor.append(child)
                inline.getparent().replace(inline, anchor)
        else:
            # Keep text editable in Word; its content uses a table as before.
            cols = min(doc['copies'], max(1, round(math.sqrt(doc['copies'] * width / height))))
            rows = math.ceil(doc['copies'] / cols)
            table = word.add_table(rows=rows, cols=cols)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            table.autofit = False
            for col in table.columns:
                col.width = Mm((width - 2 * margin) / cols)
            for i, row in enumerate(table.rows):
                row.height = Mm(max(1, (height - 2 * margin - 5) / rows))
                row.height_rule = WD_ROW_HEIGHT_RULE.EXACTLY
                for j, cell in enumerate(row.cells):
                    if i * cols + j >= doc['copies']:
                        continue
                    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
                    p = cell.paragraphs[0]
                    p.alignment = 1
                    p.paragraph_format.space_after = Mm(0)
                    if doc['preview']:
                        cell_w = (width - 2 * margin) / cols
                        cell_h = (height - 2 * margin - 5) / rows
                        _, _, text_height = paragraph(doc['body'], (cell_w - 4) * mm, (cell_h - 6) * mm)
                        avail = cell_h - 6 - text_height / mm
                        if avail <= 0:
                            raise HTTPException(422, 'Reducí el texto para incluir la imagen.')
                        p.add_run().add_picture(doc['preview'], width=Mm(cell_w - 4), height=Mm(avail))
                        p.add_run('\n')
                    if doc['body']:
                        p.add_run(doc['body'])
        word.save(buffer)
        output = buffer.getvalue()
        mime = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    return Response(output, media_type=mime, headers={
        'Content-Disposition': f'attachment; filename="Copito-{doc["copies"]}-copias.{fmt}"'})


class EngineSettings(BaseModel):
    url: str = Field(default='http://127.0.0.1:8188', max_length=300)


class RecreateRequest(BaseModel):
    instructions: str = Field(default='', max_length=2000)
    negative: str = Field(default='', max_length=2000)


class GenerateImageRequest(BaseModel):
    prompt: constr(strip_whitespace=True, min_length=1, max_length=2000)
    provider: Literal['openai', 'flux'] = 'openai'
    api_key: SecretStr | None = None


class OpenAIEditRequest(BaseModel):
    instructions: constr(strip_whitespace=True, max_length=2000) = ''
    api_key: SecretStr | None = None


class AcceptImage(BaseModel):
    token: str = Field(min_length=32, max_length=32, pattern=r'^[a-f0-9]{32}$')


def engine_settings():
    path = DATA / 'image-engine.json'
    return json.loads(path.read_text()) if path.exists() else {'url': 'http://127.0.0.1:8188'}


@app.get('/api/image-engine')
def read_engine():
    return engine_settings() | {'model': 'Qwen Image Edit'}


@app.put('/api/image-engine')
def save_engine(settings: EngineSettings):
    from .image_engine import validate_url
    try: url = validate_url(settings.url)
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc
    with tempfile.NamedTemporaryFile(mode='w', dir=DATA, delete=False) as file:
        json.dump({'url': url}, file)
    Path(file.name).replace(DATA / 'image-engine.json')
    return {'url': url, 'model': 'Qwen Image Edit'}


def engine_call(operation):
    from .image_engine import EngineError
    try:
        with httpx.Client(base_url=engine_settings()['url'], timeout=60, trust_env=False) as client:
            return operation(client)
    except EngineError as exc: raise HTTPException(503, str(exc)) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(503, 'No se pudo completar la solicitud a ComfyUI. Abrilo, verificá la dirección y que Qwen Image Edit esté instalado.') from exc
    except (KeyError, ValueError, OSError) as exc:
        raise HTTPException(502, 'ComfyUI devolvió una respuesta o imagen no válida.') from exc


@app.post('/api/image-engine/check')
def check_engine():
    from .image_engine import check
    return engine_call(check)


def call_openai(request, key, prompt, source=None):
    from .image_engine import EngineError, openai_image
    protected = bool(os.getenv('COPITO_TOKEN'))
    if not protected and request.url.scheme != 'https':
        raise HTTPException(403, 'Usá la APK o abrí Copito por HTTPS para enviar una clave.')
    secret = (key.get_secret_value().strip() if key else '') or (os.getenv('OPENAI_API_KEY', '') if protected else '')
    if not secret:
        raise HTTPException(422, 'Ingresá tu clave de la API de OpenAI.')
    if not re.fullmatch(r'[A-Za-z0-9_-]{8,512}', secret):
        raise HTTPException(422, 'Revisá el formato de tu clave de OpenAI.')
    try:
        with httpx.Client(base_url='https://api.openai.com', headers={'Authorization': f'Bearer {secret}'},
                          timeout=httpx.Timeout(180, connect=10), trust_env=False) as client:
            return openai_image(client, prompt, source)
    except EngineError as exc:
        raise HTTPException(502, str(exc)) from exc
    except httpx.TimeoutException as exc:
        raise HTTPException(504, 'OpenAI tardó demasiado. Revisá el uso antes de volver a generar.') from exc
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, OSError) as exc:
        raise HTTPException(502, 'No se pudo recibir una imagen válida de OpenAI.') from exc


def normalize_ai_image(output):
    from .image_engine import IMAGE_LIMIT
    if len(output) > IMAGE_LIMIT:
        raise HTTPException(502, 'La imagen generada supera los 20 MB.')
    try:
        with Image.open(io.BytesIO(output)) as image:
            width, height = image.size
            if width * height > 8_000_000:
                raise ValueError('Imagen demasiado grande')
            buffer = io.BytesIO()
            image.convert('RGBA').save(buffer, format='PNG')
        return buffer.getvalue(), width, height
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        raise HTTPException(502, 'El motor no devolvió una imagen válida o es demasiado grande.') from exc


@app.post('/api/images/generate', status_code=201)
def create_ai_image(request: Request, payload: GenerateImageRequest):
    from .image_engine import generate_flux
    if payload.provider == 'flux':
        output = engine_call(lambda client: generate_flux(client, payload.prompt))
    else:
        output = call_openai(request, payload.api_key, payload.prompt)
    png, width, height = normalize_ai_image(output)
    ident = uuid.uuid4().hex
    path = DATA / f'{ident}.preview.png'
    try:
        path.write_bytes(png)
        with connection() as db:
            db.execute('INSERT INTO documents (id,name,kind,source,preview,width,height,copies,margin,body,created) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                       (ident, 'Imagen IA', 'image', '', str(path), width, height, 1, 0, '',
                        datetime.now(timezone.utc).isoformat()))
    except (OSError, sqlite3.Error):
        path.unlink(missing_ok=True)
        raise
    return public(get_document(ident))


@app.post('/api/documents/{doc_id}/ocr')
@app.post('/api/documents/{doc_id}/uppercase')
def removed_ocr(doc_id: str):
    get_document(doc_id)
    raise HTTPException(410, 'La conversión por OCR fue retirada. Usá Recrear con IA para generar una imagen nueva.')


class CropRequest(BaseModel):
    left: float = Field(ge=0, le=1)
    top: float = Field(ge=0, le=1)
    right: float = Field(ge=0, le=1)
    bottom: float = Field(ge=0, le=1)


@app.post('/api/documents/{doc_id}/crop')
def crop_image(doc_id: str, crop: CropRequest):
    doc = get_document(doc_id)
    if not doc['preview']:
        raise HTTPException(422, 'Adjuntá una imagen o un PDF para recortar.')
    if crop.left >= crop.right or crop.top >= crop.bottom:
        raise HTTPException(422, 'Seleccioná un área de recorte válida.')
    with Image.open(image_path(doc)) as image:
        width, height = image.size
        box = (int(crop.left * width), int(crop.top * height),
               min(width, math.ceil(crop.right * width)), min(height, math.ceil(crop.bottom * height)))
        if box[2] <= box[0] or box[3] <= box[1]:
            raise HTTPException(422, 'Seleccioná un área de recorte válida.')
        result = image.crop(box)
        path = DATA / f'{doc_id}.crop-{uuid.uuid4().hex}.png'
        result.save(path, format='PNG')
    with connection() as db:
        changed = db.execute('UPDATE documents SET crop_preview=?, uppercase_enabled=0, width=?, height=? WHERE id=?',
                             (str(path), result.width, result.height, doc_id)).rowcount
    if not changed:
        path.unlink(missing_ok=True)
        raise HTTPException(404, 'El documento fue eliminado.')
    if doc['crop_preview']:
        Path(doc['crop_preview']).unlink(missing_ok=True)
    return public(get_document(doc_id))


class AdjustRequest(BaseModel):
    brightness: float = Field(default=1.0, ge=0.5, le=1.5)
    contrast: float = Field(default=1.0, ge=0.5, le=1.5)
    saturation: float = Field(default=1.0, ge=0.0, le=2.0)
    max_width: int = Field(default=0, ge=0, le=10000)


@app.post('/api/documents/{doc_id}/adjust')
def adjust_image(doc_id: str, adjustment: AdjustRequest):
    doc = get_document(doc_id)
    if not doc['preview']: raise HTTPException(422, 'Adjuntá una imagen.')
    with Image.open(image_path(doc)) as source:
        result = ImageEnhance.Brightness(source.convert('RGB')).enhance(adjustment.brightness)
        result = ImageEnhance.Contrast(result).enhance(adjustment.contrast)
        result = ImageEnhance.Color(result).enhance(adjustment.saturation)
        if adjustment.max_width and adjustment.max_width < result.width:
            result.thumbnail((adjustment.max_width, result.height), Image.Resampling.LANCZOS)
        path = DATA / f'{doc_id}.crop-{uuid.uuid4().hex}.png'
        result.save(path, format='PNG')
    with connection() as db:
        changed = db.execute('UPDATE documents SET crop_preview=?, uppercase_enabled=0, width=?, height=? WHERE id=?',
                             (str(path), result.width, result.height, doc_id)).rowcount
    if not changed:
        path.unlink(missing_ok=True)
        raise HTTPException(404, 'El documento fue eliminado.')
    if doc['crop_preview']: Path(doc['crop_preview']).unlink(missing_ok=True)
    return public(get_document(doc_id))


@app.get('/api/documents/{doc_id}/image.jpg')
def jpeg_image(doc_id: str, dpi: int = 300):
    if not 72 <= dpi <= 600: raise HTTPException(422, 'Elegí entre 72 y 600 DPI.')
    doc = get_document(doc_id)
    if not doc['preview']: raise HTTPException(422, 'Adjuntá una imagen.')
    with Image.open(image_path(doc)) as source:
        image = source.convert('RGBA')
        background = Image.new('RGB', image.size, 'white')
        background.paste(image, mask=image.getchannel('A'))
        out = io.BytesIO()
        background.save(out, format='JPEG', quality=90, dpi=(dpi, dpi))
    return Response(out.getvalue(), media_type='image/jpeg', headers={'Content-Disposition':'attachment; filename="Copito.jpg"'})


class TextLine(BaseModel):
    text: str = Field(max_length=1000)
    left: int = Field(ge=0)
    top: int = Field(ge=0)
    right: int = Field(ge=0)
    bottom: int = Field(ge=0)

class TextOverlay(BaseModel):
    lines: list[TextLine] = Field(max_items=500)


@app.post('/api/documents/{doc_id}/uppercase-preview')
def uppercase_preview(doc_id: str, request: TextOverlay):
    doc = get_document(doc_id)
    if not doc['preview'] or not request.lines: raise HTTPException(422, 'No hay texto para transformar.')
    with Image.open(image_path(doc)) as original:
        image = original.convert('RGB')
        width, height = image.size
        for line in request.lines:
            if not (0 <= line.left < line.right <= width and 0 <= line.top < line.bottom <= height):
                raise HTTPException(422, 'El área de texto no coincide con la imagen. Repetí el reconocimiento.')
        draw = ImageDraw.Draw(image)
        font_path = ROOT / 'static' / 'assets' / 'DejaVuSans.ttf'
        for line in request.lines:
            text = line.text.upper().replace('\n', ' ')
            box = (line.left, line.top, line.right, line.bottom)
            # Sample nearby background; complex backgrounds may need manual correction.
            sample_x = min(width - 1, max(0, line.left - 2))
            sample_y = min(height - 1, max(0, line.top - 2))
            background = image.getpixel((sample_x, sample_y))
            draw.rectangle(box, fill=background)
            color = 'black' if sum(background) > 384 else 'white'
            low, high = 1, min(512, line.bottom-line.top)
            while low < high:
                size = (low + high + 1) // 2
                font = ImageFont.truetype(str(font_path), size)
                if draw.textlength(text, font=font) <= line.right-line.left and draw.textbbox((0,0), text, font=font)[3] <= line.bottom-line.top:
                    low = size
                else:
                    high = size - 1
            font = ImageFont.truetype(str(font_path), low)
            if draw.textlength(text, font=font) > line.right-line.left:
                raise HTTPException(422, 'El texto es demasiado largo para el espacio detectado.')
            draw.text((line.left, line.top), text, font=font, fill=color)
        token = uuid.uuid4().hex
        path = DATA / f'{doc_id}.candidate-{token}.png'
        image.save(path, format='PNG')
    with connection() as db:
        updated = db.execute('UPDATE documents SET candidate=? WHERE id=?', (str(path), doc_id)).rowcount
    if not updated:
        path.unlink(missing_ok=True)
        raise HTTPException(404, 'El documento fue eliminado.')
    if doc['candidate'] and doc['candidate'] != doc['uppercase_preview']: Path(doc['candidate']).unlink(missing_ok=True)
    return {'token': token, 'preview_url': f'/api/documents/{doc_id}/candidate/{token}'}


@app.get('/api/documents/{doc_id}/original')
def original_preview(doc_id: str):
    doc = get_document(doc_id)
    if not doc['preview']: raise HTTPException(404)
    return FileResponse(doc['preview'], media_type='image/png')


@app.post('/api/documents/{doc_id}/recreate')
def recreate(doc_id: str, request: RecreateRequest):
    from .image_engine import generate
    doc = get_document(doc_id)
    if not doc['preview']:
        raise HTTPException(422, 'Adjuntá una imagen o un PDF para usarlo como referencia.')
    output = engine_call(lambda client: generate(client, image_path(doc), request.instructions, request.negative))
    return save_ai_candidate(doc_id, output)


@app.post('/api/documents/{doc_id}/openai-uppercase')
def openai_uppercase(doc_id: str, request: Request, payload: OpenAIEditRequest):
    from .image_engine import PROMPT
    doc = get_document(doc_id)
    if not doc['preview']:
        raise HTTPException(422, 'Adjuntá una imagen o un PDF para usarlo como referencia.')
    output = call_openai(request, payload.api_key, PROMPT + payload.instructions, image_path(doc))
    png, _, _ = normalize_ai_image(output)
    return save_ai_candidate(doc_id, png)


def save_ai_candidate(doc_id, output):
    token = uuid.uuid4().hex
    path = DATA / f'{doc_id}.candidate-{token}.png'
    try:
        path.write_bytes(output)
        with connection() as db:
            db.execute('BEGIN IMMEDIATE')
            doc = select_document(db, doc_id)
            db.execute('UPDATE documents SET candidate=? WHERE id=?', (str(path), doc_id))
    except (HTTPException, OSError, sqlite3.Error):
        path.unlink(missing_ok=True)
        raise
    if doc['candidate'] and doc['candidate'] != doc['uppercase_preview']: Path(doc['candidate']).unlink(missing_ok=True)
    return {'token': token, 'preview_url': f'/api/documents/{doc_id}/candidate/{token}'}


@app.get('/api/documents/{doc_id}/candidate/{token}')
def candidate_preview(doc_id: str, token: str):
    doc = get_document(doc_id)
    if not doc['candidate'] or Path(doc['candidate']).name != f'{doc_id}.candidate-{token}.png':
        raise HTTPException(404)
    return FileResponse(doc['candidate'], media_type='image/png')


@app.post('/api/documents/{doc_id}/recreate/accept')
def accept_recreation(doc_id: str, request: AcceptImage):
    expected = f'{doc_id}.candidate-{request.token}.png'
    # Keep the candidate file for its review URL; original file always remains intact.
    with connection() as db:
        db.execute('BEGIN IMMEDIATE')
        doc = select_document(db, doc_id)
        if not doc['candidate'] or Path(doc['candidate']).name != expected:
            raise HTTPException(409, 'La vista previa cambió. Generá una nueva imagen o revisá la última.')
        with Image.open(doc['candidate']) as image:
            width, height = image.size
        db.execute('UPDATE documents SET uppercase_preview=?, uppercase_enabled=1, width=?, height=? WHERE id=?',
                   (doc['candidate'], width, height, doc_id))
    if doc['uppercase_preview'] and doc['uppercase_preview'] != doc['candidate']:
        Path(doc['uppercase_preview']).unlink(missing_ok=True)
    return public(get_document(doc_id))


@app.post('/api/documents/{doc_id}/restore')
def restore_original(doc_id: str):
    doc = get_document(doc_id)
    if not doc['preview']:
        raise HTTPException(422, 'No hay imagen original.')
    with Image.open(doc['preview']) as image:
        width, height = image.size
    with connection() as db:
        db.execute("UPDATE documents SET uppercase_enabled=0, crop_preview='', width=?, height=? WHERE id=?", (width, height, doc_id))
    if doc['crop_preview']:
        Path(doc['crop_preview']).unlink(missing_ok=True)
    return public(get_document(doc_id))


@app.get('/api/documents/{doc_id}/print', response_class=Response)
def print_preview(doc_id: str, color: Literal['color', 'grayscale'] = 'color'):
    doc = get_document(doc_id)
    rendered = export(doc_id, 'png').body
    if color == 'grayscale':
        with Image.open(io.BytesIO(rendered)) as image:
            buffer = io.BytesIO()
            ImageOps.grayscale(image).save(buffer, format='PNG')
            rendered = buffer.getvalue()
    encoded = base64.b64encode(rendered).decode('ascii')
    width, height = page_dimensions(doc['orientation'])
    orientation = 'landscape' if doc['orientation'] == 'horizontal' else 'portrait'
    html = f'''<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Imprimir · Copito IA</title>
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#edf0e9;font:14px system-ui;color:#29352f}}
header{{background:white;padding:16px;position:sticky;top:0;z-index:1;box-shadow:0 2px 12px #0001}}
h1{{font-size:18px;margin:0 0 12px}}p{{font-size:12px;line-height:1.5}}button,select{{font:inherit;padding:10px;border-radius:8px;border:1px solid #c5d2ba}}button{{background:#354d40;color:white;cursor:pointer}}
.sheet{{width:min(94vw,{width}mm);aspect-ratio:{width}/{height};margin:22px auto;box-shadow:0 5px 20px #0002;background:white}}
.sheet img{{width:100%;height:100%;display:block}}@page{{size:A4 {orientation};margin:0}}
@media print{{html,body{{width:{width}mm;height:{height}mm;background:white;margin:0;padding:0}}header{{display:none}}.sheet{{position:absolute;left:0;top:0;width:{width}mm;height:{height}mm;margin:0;box-shadow:none;break-inside:avoid}}.sheet img{{print-color-adjust:exact;-webkit-print-color-adjust:exact}}}}
</style></head><body><header><h1>Vista previa de impresión · A4 {doc['orientation']}</h1>
<label>Modo <select id="color" aria-label="Modo de impresión"><option value="color" {'selected' if color == 'color' else ''}>A color</option><option value="grayscale" {'selected' if color == 'grayscale' else ''}>Blanco y negro</option></select></label>
<button id="print">Seleccionar impresora e imprimir</button>
<p>Elegí tu impresora, el número de hojas y el tamaño A4 en el diálogo del sistema. Usá escala 100 %, sin encabezados ni pies. Para llegar al borde, tu impresora debe admitir impresión sin bordes.</p></header>
<div class="sheet"><img id="page" src="data:image/png;base64,{encoded}" alt="Hoja preparada para imprimir"></div>
<script>document.getElementById('color').onchange=e=>{{location.search='?color='+e.target.value;}};
document.getElementById('print').onclick=async()=>{{await document.getElementById('page').decode();window.print();}};</script></body></html>'''
    return Response(html, media_type='text/html', headers={'Cache-Control': 'no-store'})
