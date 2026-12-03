<!-- coderabbit-ai-generated:v1 -->

# Copito IA para Android (adaptación de prueba)

Este proyecto reutiliza la interfaz y el backend Python del paquete Linux incluido en el repositorio. Es una reconstrucción: el código fuente de la APK anterior no estaba disponible. El `.deb` original no se modificó.

## Qué incluye

Selección de fotos o documentos, recorte, brillo, contraste, saturación, reducción de tamaño, JPEG con metadatos de 300 DPI, vista previa de reconocimiento de texto en el dispositivo con ML Kit, y exportaciones PDF, PNG y DOCX. Se puede revisar y corregir el texto detectado antes de generar la vista previa en mayúsculas y restaurar la imagen original. El relleno del fondo de texto es aproximado y puede no preservar dibujos o fondos complejos. La impresión usa el panel de impresión de Android; el servicio de impresión y la impresora deben estar configurados en el teléfono. El número de píxeles y el tamaño físico determinan el detalle real de impresión: la etiqueta DPI por sí sola no añade resolución.

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:aa6b0161b9e9858998b98bcbd1f3dd7f1e94d1f0040b63ae8b02ee10c9bb7d18 -->

## Generar y editar con IA

- Desde Inicio, elegí **Generar imagen con IA** y describí lo que querés. La imagen se guarda en **Mis documentos** y se abre en el editor para recortar, imprimir o descargar.
- Para una foto, adjuntala, abrila en el editor y elegí **Imprenta MAYÚSCULA · Recrear con IA**. Revisá palabras, signos y acentos en la vista previa antes de aplicarla. El original se conserva.
- **OpenAI Image API:** requiere conexión, una clave de un proyecto con acceso a GPT Image y facturación de la API. La APK envía la clave directamente a OpenAI por HTTPS y no la guarda. Se envía la descripción y, para una edición, la imagen de referencia. Usá una clave de un proyecto propio y no compartas el archivo de configuración de tu proveedor.
- **ComfyUI / PyTorch:** ejecutá ComfyUI en una computadora accesible desde el teléfono. Para texto a imagen, instalá `flux1-schnell-fp8.safetensors` en `models/checkpoints/`, siguiendo el [ejemplo oficial de FLUX](https://comfyanonymous.github.io/ComfyUI_examples/flux/#simple-to-use-fp8-checkpoint-version). Para editar una referencia, sigue la [guía de Qwen Image Edit](https://docs.comfy.org/tutorials/image/qwen/qwen-image-edit); Copito comprueba los archivos requeridos al usar ese motor. Ingresá la dirección de tu equipo en el diálogo. PyTorch y los modelos corren en esa computadora.
- El botón de OCR local sigue disponible si preferís corregir el texto detectado manualmente.

## APK de imágenes

Compilá con `./gradlew :app:assembleDebug -PimageEdition`. Mantiene Android 7.0 como mínimo y admite ARM de 32 y 64 bits. Se instala separada como «Copito IA Imágenes» para conservar la APK original instalada; cada una tiene su biblioteca.

<!-- /coderabbit-ai-generated:v1 -->

## Compilar

Instala JDK 17, Python 3.11 y Android SDK 35; configura `ANDROID_HOME` y acepta las licencias del SDK. Después ejecuta:

```sh
cd android
./gradlew :app:assembleDebug
```

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:20aa00bf2ec5d5fb2ca25ba76998cdf191bf79cb048c066d5714d4ee600c8ee5 -->

La salida es `app/build/outputs/apk/debug/app-debug.apk` para `armeabi-v7a` (ARM de 32 bits), con mínimo Android 7.0 (API 24). Es una compilación de depuración, no una versión firmada para distribución. Una APK anterior con el mismo identificador y otra firma puede impedir la actualización: guarda los datos antes de tomar medidas, pues desinstalar una app normalmente elimina sus datos locales.

<!-- /coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:c43fedfc4c7050d6430a05c49f4b96200f1d37a5d4e02143f3ae6c634c2339bd -->

Para generar una copia independiente destinada a probar la instalación en el A01, usa `./gradlew :app:assembleDebug -Pa01SideBySide`. Se instala con identificador `com.copito.ia.a01` y nombre «Copito IA A01», junto a la versión anterior. Android almacena sus documentos por separado; esta copia no importa automáticamente los archivos de la otra app. Es una alternativa para descartar un conflicto de firma, no una garantía de compatibilidad con el teléfono.

Para pruebas en un emulador x86_64 se puede compilar con `./gradlew :app:assembleDebug -PemulatorBuild`; esta variante no contiene las bibliotecas ARM.

<!-- /coderabbit-ai-generated:v1 -->

## Verificación

Las pruebas del backend usan pytest, HTTPX y PyMuPDF en una instalación de Python 3.11:

```sh
PYTHONPATH=app/src/main/python python -m pytest -q tests/test_crop_and_exports.py
node --check app/src/main/python/copito/static/app.js
```

Es imprescindible probar instalación, selector, OCR, renderizado PDF e impresión en Android y con la impresora real. La compatibilidad con la Epson L3250 depende del servicio de impresión disponible y la conexión de red o Wi-Fi Direct.
