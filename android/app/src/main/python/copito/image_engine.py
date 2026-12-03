"""Image generation and editing through ComfyUI and OpenAI."""
from __future__ import annotations
import base64
import io
import secrets
import time
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageOps

MODELS = {'UNETLoader': ('unet_name', 'qwen_image_edit_fp8_e4m3fn.safetensors'),
          'CLIPLoader': ('clip_name', 'qwen_2.5_vl_7b_fp8_scaled.safetensors'),
          'VAELoader': ('vae_name', 'qwen_image_vae.safetensors')}
REQUIRED = set(MODELS) | {'LoadImage', 'TextEncodeQwenImageEdit', 'ModelSamplingAuraFlow',
                          'CFGNorm', 'VAEEncode', 'KSampler', 'VAEDecode', 'SaveImage'}
PROMPT = '''Use the attached image as the edit target and visual reference. Recreate the entire image cleanly with very high visual fidelity. Understand the existing Spanish text visually and render ALL existing text in UPPERCASE PRINT LETTERS. Preserve the exact wording, accents, punctuation and numbers. Preserve the original composition, layout, text locations, illustrations, objects, colors, background and relative proportions. Replace the lettering as part of the recreated artwork, with consistent readable typography. Preserve non-text details. Do not add any text or objects. Produce one complete image, not a sheet of repeated copies. Additional user instructions: '''
NEGATIVE = 'lowercase letters, duplicated text, overlapping text, ghost letters, illegible words, spelling mistakes, missing accents, changed numbers, extra text, watermark, altered layout, cropped edges, missing illustrations, blurry typography'
FLUX_CHECKPOINT = 'flux1-schnell-fp8.safetensors'
OPENAI_MODEL = 'gpt-image-1'
IMAGE_LIMIT = 20 * 1024 * 1024


class EngineError(RuntimeError):
    pass


def validate_url(value):
    value = value.strip().rstrip('/')
    parts = urlsplit(value)
    if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or parts.path not in ('', '/'):
        raise ValueError('Usá la dirección de ComfyUI, por ejemplo http://127.0.0.1:8188, sin ruta ni credenciales.')
    return value


def check(client):
    result = client.get('/object_info'); result.raise_for_status()
    info = result.json()
    if not isinstance(info, dict):
        raise EngineError('ComfyUI devolvió una lista de nodos no válida.')
    missing = sorted(REQUIRED - info.keys())
    for node, (field, filename) in MODELS.items():
        options = info.get(node, {}).get('input', {}).get('required', {}).get(field, [[]])[0]
        if filename not in options:
            missing.append(filename)
    if missing:
        raise EngineError('ComfyUI necesita estos nodos o modelos: ' + ', '.join(missing))
    return {'ready': True, 'model': 'Qwen Image Edit', 'message': 'ComfyUI y los archivos del modelo están disponibles. La generación requiere memoria suficiente.'}


def workflow(filename, instructions, negative):
    def node(kind, **inputs): return {'class_type': kind, 'inputs': inputs}
    return {
        '1': node('LoadImage', image=filename),
        '2': node('UNETLoader', unet_name=MODELS['UNETLoader'][1], weight_dtype='default'),
        '3': node('CLIPLoader', clip_name=MODELS['CLIPLoader'][1], type='qwen_image', device='default'),
        '4': node('VAELoader', vae_name=MODELS['VAELoader'][1]),
        '5': node('ModelSamplingAuraFlow', model=['2', 0], shift=3.0),
        '6': node('CFGNorm', model=['5', 0], strength=1.0),
        '7': node('TextEncodeQwenImageEdit', clip=['3', 0], vae=['4', 0], image=['1', 0], prompt=PROMPT + instructions),
        '8': node('TextEncodeQwenImageEdit', clip=['3', 0], vae=['4', 0], image=['1', 0], prompt=NEGATIVE + '. ' + negative),
        '9': node('VAEEncode', pixels=['1', 0], vae=['4', 0]),
        '10': node('KSampler', model=['6', 0], positive=['7', 0], negative=['8', 0], latent_image=['9', 0], seed=secrets.randbelow(2**53), steps=20, cfg=2.5, sampler_name='euler', scheduler='simple', denoise=1.0),
        '11': node('VAEDecode', samples=['10', 0], vae=['4', 0]),
        '12': node('SaveImage', images=['11', 0], filename_prefix='Copito-Recreacion'),
    }


def generate(client, source, instructions='', negative='', deadline_seconds=600):
    check(client)
    with Image.open(source) as original:
        image = ImageOps.exif_transpose(original).convert('RGBA')
        image.thumbnail((1536, 1536), Image.Resampling.LANCZOS)
        background = Image.new('RGB', image.size, 'white')
        background.paste(image, mask=image.getchannel('A'))
        buffer = io.BytesIO(); background.save(buffer, format='PNG')
    uploaded = client.post('/upload/image', files={'image': ('copito-' + secrets.token_hex(8) + '.png', buffer.getvalue(), 'image/png')}, data={'type': 'input', 'overwrite': 'false'})
    uploaded.raise_for_status(); uploaded = uploaded.json()
    filename = '/'.join(filter(None, [uploaded.get('subfolder'), uploaded['name']]))
    return run_workflow(client, workflow(filename, instructions, negative), '12', deadline_seconds)


def generate_flux(client, prompt, deadline_seconds=600):
    def node(kind, **inputs): return {'class_type': kind, 'inputs': inputs}
    graph = {
        '1': node('CheckpointLoaderSimple', ckpt_name=FLUX_CHECKPOINT),
        '2': node('CLIPTextEncode', clip=['1', 1], text=prompt),
        '3': node('CLIPTextEncode', clip=['1', 1], text=''),
        '4': node('EmptySD3LatentImage', width=1024, height=1024, batch_size=1),
        '5': node('KSampler', model=['1', 0], positive=['2', 0], negative=['3', 0],
                  latent_image=['4', 0], seed=secrets.randbelow(2**53), steps=4, cfg=1.0,
                  sampler_name='euler', scheduler='simple', denoise=1.0),
        '6': node('VAEDecode', samples=['5', 0], vae=['1', 2]),
        '7': node('SaveImage', images=['6', 0], filename_prefix='Copito-FLUX'),
    }
    return run_workflow(client, graph, '7', deadline_seconds)


def run_workflow(client, graph, output_node, deadline_seconds):
    queued = client.post('/prompt', json={'prompt': graph})
    queued.raise_for_status(); queued = queued.json()
    if queued.get('node_errors') or not queued.get('prompt_id'):
        raise EngineError('ComfyUI rechazó el flujo. Revisá los modelos y la versión de ComfyUI.')
    prompt_id = queued['prompt_id']
    end = time.monotonic() + deadline_seconds
    while time.monotonic() < end:
        response = client.get('/history/' + prompt_id); response.raise_for_status()
        history = response.json().get(prompt_id)
        if history:
            if history.get('status', {}).get('status_str') == 'error':
                raise EngineError('ComfyUI no pudo generar la imagen. Revisá su consola: puede faltar memoria o un modelo compatible.')
            # Fetch only the expected SaveImage node, never a random preview from the graph.
            images = history.get('outputs', {}).get(output_node, {}).get('images', [])
            if images:
                output = client.get('/view', params={k: images[0].get(k, '') for k in ('filename', 'subfolder', 'type')})
                output.raise_for_status()
                if len(output.content) > 40 * 1024 * 1024:
                    raise EngineError('La imagen generada supera los 40 MB.')
                with Image.open(io.BytesIO(output.content)) as generated:
                    if generated.width * generated.height > 40_000_000:
                        raise EngineError('La imagen generada supera los 40 megapíxeles.')
                    result = io.BytesIO(); generated.convert('RGBA').save(result, format='PNG')
                return result.getvalue()
            if history.get('status', {}).get('completed'):
                raise EngineError('ComfyUI terminó sin devolver una imagen.')
        time.sleep(1)
    # Remove only our queued job; never interrupt another user's running generation.
    try: client.post('/queue', json={'delete': [prompt_id]})
    except httpx.HTTPError: pass
    raise EngineError('La generación superó los 10 minutos. Si ya estaba ejecutándose, puede continuar en ComfyUI; revisá su consola antes de repetir.')


def openai_image(client, prompt, source=None):
    options = {'model': OPENAI_MODEL, 'prompt': prompt, 'size': '1024x1024', 'quality': 'medium',
               'output_format': 'png'}
    if source is None:
        response = client.post('/v1/images/generations', json=options)
    else:
        with Image.open(source) as original:
            original.thumbnail((1536, 1536), Image.Resampling.LANCZOS)
            size = ('1536x1024' if original.width > original.height else
                    '1024x1536' if original.height > original.width else '1024x1024')
            buffer = io.BytesIO()
            original.convert('RGBA').save(buffer, format='PNG')
        response = client.post('/v1/images/edits', data=options | {'input_fidelity': 'high', 'size': size},
                               files={'image[]': ('referencia.png', buffer.getvalue(), 'image/png')})
    if response.status_code in (401, 403):
        raise EngineError('OpenAI rechazó la clave o el acceso al modelo. Revisá tu proyecto de la API.')
    if response.status_code == 429:
        raise EngineError('OpenAI alcanzó un límite de uso. Revisá la cuota y la facturación de tu proyecto.')
    if response.status_code >= 400:
        raise EngineError('OpenAI no pudo generar la imagen. Revisá la solicitud y el acceso al modelo.')
    encoded = response.json()['data'][0]['b64_json']
    if not isinstance(encoded, str) or len(encoded) > ((IMAGE_LIMIT + 2) // 3) * 4:
        raise EngineError('La imagen que devolvió OpenAI es demasiado grande o no es válida.')
    return base64.b64decode(encoded, validate=True)
