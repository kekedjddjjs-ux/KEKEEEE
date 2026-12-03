<!-- coderabbit-ai-generated:v1 -->

# Copito IA para Android (adaptación de prueba)

Este proyecto reutiliza la interfaz y el backend Python del paquete Linux incluido en el repositorio. Es una reconstrucción: el código fuente de la APK anterior no estaba disponible. El `.deb` original no se modificó.

## Qué incluye

Selección de fotos o documentos, recorte, brillo, contraste, saturación, reducción de tamaño, JPEG con metadatos de 300 DPI, vista previa de reconocimiento de texto en el dispositivo con ML Kit, y exportaciones PDF, PNG y DOCX. Se puede revisar y corregir el texto detectado antes de generar la vista previa en mayúsculas y restaurar la imagen original. El relleno del fondo de texto es aproximado y puede no preservar dibujos o fondos complejos. La impresión usa el panel de impresión de Android; el servicio de impresión y la impresora deben estar configurados en el teléfono. El número de píxeles y el tamaño físico determinan el detalle real de impresión: la etiqueta DPI por sí sola no añade resolución.

El motor de recreación existente requiere ComfyUI y los modelos Qwen Image Edit configurados en otra máquina accesible desde el teléfono. OpenAI Image API y ControlNet no están conectados en esta versión; requieren infraestructura, modelos o credenciales adicionales. El video de YouTube incrustado se bloquea dentro de la aplicación por la seguridad del puente nativo; el enlace para abrir YouTube externamente permanece disponible.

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
