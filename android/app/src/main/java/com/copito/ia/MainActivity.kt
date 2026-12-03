package com.copito.ia

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Bundle
import android.os.CancellationSignal
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import android.print.PrintAttributes
import android.print.PrintDocumentAdapter
import android.print.PrintDocumentInfo
import android.print.PrintManager
import android.print.PageRange
import android.webkit.JavascriptInterface
import android.webkit.ValueCallback
import android.webkit.WebChromeClient
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.ServerSocket
import java.net.URL
import java.security.SecureRandom
import kotlin.concurrent.thread

class MainActivity : ComponentActivity() {
    private lateinit var web: WebView
    private var startupMessage by mutableStateOf<String?>("Preparando Copito…")
    @Volatile private var destroyed = false
    @Volatile private var serverFailed = false
    @Volatile private var pageRequested = false
    private var chooser: ValueCallback<Array<Uri>>? = null
    private var pendingExport: Pair<String, String>? = null
    private val token = ByteArray(32).also { SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it.toInt() and 255) }
    private val port = ServerSocket(0).use { it.localPort }
    private val base get() = "http://127.0.0.1:$port"
    private val idPattern = Regex("^[a-f0-9]{32}$")
    private val photoPicker = registerForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        chooser?.onReceiveValue(if (uri != null) arrayOf(uri) else null); chooser = null
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        PdfBridge.context = applicationContext
        setContent { MaterialTheme { Box(modifier = Modifier.fillMaxSize()) {
            AndroidView(modifier = Modifier.fillMaxSize(), factory = {
            WebView(it).also { view ->
                web = view
                view.settings.javaScriptEnabled = true
                view.settings.domStorageEnabled = true
                view.settings.allowFileAccess = false
                view.settings.allowContentAccess = true
                view.addJavascriptInterface(NativeActions(), "CopitoAndroid")
                view.webViewClient = object : WebViewClient() {
                    override fun onPageFinished(v: WebView, url: String) {
                        if (url == base || url == "$base/") startupMessage = null
                    }
                    override fun shouldInterceptRequest(v: WebView, request: WebResourceRequest): WebResourceResponse? {
                        val u = request.url
                        if (u.scheme == "content" || (u.scheme == "http" && u.host == "127.0.0.1" && u.port == port)) return null
                        return WebResourceResponse("text/plain", "UTF-8", 403, "Blocked", emptyMap(), ByteArrayInputStream(ByteArray(0)))
                    }
                    override fun shouldOverrideUrlLoading(v: WebView, request: WebResourceRequest): Boolean {
                        val u = request.url
                        if (u.scheme == "http" && u.host == "127.0.0.1" && u.port == port) return false
                        if (request.isForMainFrame && u.scheme in listOf("https", "http")) startActivity(Intent(Intent.ACTION_VIEW, u))
                        return true
                    }
                }
                view.webChromeClient = object : WebChromeClient() {
                    override fun onShowFileChooser(webView: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams): Boolean {
                        chooser?.onReceiveValue(null)
                        chooser = callback
                        AlertDialog.Builder(this@MainActivity).setTitle("Elegir archivo")
                            .setItems(arrayOf("Foto de la galería", "PDF, Word u otro archivo")) { _, which ->
                                if (which == 0) photoPicker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                                else {
                                    val intent = Intent(Intent.ACTION_OPEN_DOCUMENT).apply { addCategory(Intent.CATEGORY_OPENABLE); type = "*/*" }
                                    startActivityForResult(intent, 100)
                                }
                            }.setOnCancelListener { chooser?.onReceiveValue(null); chooser = null }.show()
                        return true
                    }
                }
            }
            })
            startupMessage?.let { message ->
                Column(modifier = Modifier.fillMaxSize().background(Color(0xFFF3F6EB)).padding(24.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = androidx.compose.foundation.layout.Arrangement.Center) {
                    if (!serverFailed) CircularProgressIndicator()
                    Text(message, modifier = Modifier.padding(top = 16.dp))
                }
            }
        } } }
        thread(name = "copito-wait") {
            val startedAt = SystemClock.elapsedRealtime()
            var slowMessageShown = false
            while (!destroyed && !serverFailed && !pageRequested) {
                try {
                    val c = URL("$base/api/health").openConnection() as HttpURLConnection
                    val ok = try {
                        c.setRequestProperty("X-Copito-Session", token)
                        c.connectTimeout = 1000; c.readTimeout = 5000
                        c.responseCode == 200
                    } finally { c.disconnect() }
                    if (ok) runOnUiThread {
                        if (!destroyed && !serverFailed && !pageRequested && ::web.isInitialized) {
                            pageRequested = true
                            web.loadUrl(base, mapOf("X-Copito-Session" to token))
                        }
                    }
                } catch (_: Exception) { }
                if (!slowMessageShown && SystemClock.elapsedRealtime() - startedAt >= 30000) {
                    slowMessageShown = true
                    runOnUiThread { if (!destroyed && !pageRequested && !serverFailed) startupMessage = "Copito sigue preparándose. Esperá un momento…" }
                }
                Thread.sleep(500)
            }
        }
        thread(name = "copito-server") {
            try {
                if (!Python.isStarted()) Python.start(AndroidPlatform(applicationContext))
                Python.getInstance().getModule("copito.bootstrap").callAttr("run", filesDir.absolutePath, token, port)
                if (!destroyed) error("El servidor se detuvo")
            } catch (e: Exception) {
                serverFailed = true
                runOnUiThread { if (!destroyed) startupMessage = "No se pudo iniciar Copito. Cerrá la app y volvé a abrirla." }
            }
        }
    }
    private fun openDoc(id: String, format: String): ByteArray {
        require(idPattern.matches(id) && format in listOf("pdf", "png", "docx", "jpg"))
        val path = if (format == "jpg") "/api/documents/$id/image.jpg?dpi=300" else "/api/documents/$id/export/$format"
        val c = URL(base + path).openConnection() as HttpURLConnection
        try { c.setRequestProperty("X-Copito-Session", token); c.connectTimeout = 10000; c.readTimeout = 60000; if (c.responseCode != 200) throw IllegalStateException("No se pudo preparar el archivo."); return c.inputStream.use { it.readBytes() } }
        finally { c.disconnect() }
    }
    inner class NativeActions {
        @JavascriptInterface fun ocr(id: String) {
            if (!idPattern.matches(id)) return
            thread {
                try {
                    val c = URL("$base/api/documents/$id/preview").openConnection() as HttpURLConnection
                    val imageBytes = try { c.setRequestProperty("X-Copito-Session", token); c.connectTimeout = 10000; c.readTimeout = 30000; if (c.responseCode != 200) error("No se pudo abrir la imagen."); c.inputStream.use { it.readBytes() } } finally { c.disconnect() }
                    val bitmap = BitmapFactory.decodeByteArray(imageBytes, 0, imageBytes.size) ?: error("No se pudo leer la imagen.")
                    val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
                    recognizer.process(InputImage.fromBitmap(bitmap, 0)).addOnSuccessListener { result ->
                        val lines = JSONArray()
                        for (block in result.textBlocks) for (line in block.lines) {
                            val box = line.boundingBox ?: continue
                            val left = box.left.coerceIn(0, bitmap.width)
                            val top = box.top.coerceIn(0, bitmap.height)
                            val right = box.right.coerceIn(0, bitmap.width)
                            val bottom = box.bottom.coerceIn(0, bitmap.height)
                            if (right <= left || bottom <= top) continue
                            lines.put(JSONObject().put("text", line.text).put("left", left).put("top", top).put("right", right).put("bottom", bottom))
                        }
                        sendOcr(JSONObject().put("id", id).put("lines", lines)); bitmap.recycle(); recognizer.close()
                    }.addOnFailureListener { error -> sendOcr(JSONObject().put("id", id).put("error", error.message ?: "No se pudo reconocer el texto.")); bitmap.recycle(); recognizer.close() }
                } catch (error: Exception) { sendOcr(JSONObject().put("id", id).put("error", error.message ?: "No se pudo reconocer el texto.")) }
            }
        }
        private fun sendOcr(result: JSONObject) { runOnUiThread { if (::web.isInitialized) web.evaluateJavascript("window.copitoOcrResult && window.copitoOcrResult(${JSONObject.quote(result.toString())})", null) } }
        @JavascriptInterface fun print(id: String) { if (!idPattern.matches(id)) return; runOnUiThread {
            val manager = getSystemService(PRINT_SERVICE) as PrintManager
            manager.print("Copito IA", PdfAdapter(id), PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build())
        } }
        @JavascriptInterface fun export(id: String, format: String) { if (!idPattern.matches(id) || format !in listOf("pdf", "png", "docx", "jpg")) return; runOnUiThread {
            pendingExport = id to format
            val type = when (format) { "pdf" -> "application/pdf"; "png" -> "image/png"; "jpg" -> "image/jpeg"; else -> "application/vnd.openxmlformats-officedocument.wordprocessingml.document" }
            val intent = Intent(Intent.ACTION_CREATE_DOCUMENT).apply { addCategory(Intent.CATEGORY_OPENABLE); this.type = type; putExtra(Intent.EXTRA_TITLE, "Copito.$format") }
            startActivityForResult(intent, 101)
        } }
    }
    inner class PdfAdapter(private val id: String) : PrintDocumentAdapter() {
        override fun onLayout(oldAttributes: PrintAttributes?, newAttributes: PrintAttributes?, cancellationSignal: CancellationSignal, callback: LayoutResultCallback, extras: Bundle?) {
            if (cancellationSignal.isCanceled) callback.onLayoutCancelled() else callback.onLayoutFinished(PrintDocumentInfo.Builder("Copito.pdf").setContentType(PrintDocumentInfo.CONTENT_TYPE_DOCUMENT).setPageCount(1).build(), true)
        }
        override fun onWrite(pages: Array<out PageRange>, destination: ParcelFileDescriptor, cancellationSignal: CancellationSignal, callback: WriteResultCallback) {
            thread { try {
                val pdf = openDoc(id, "pdf")
                if (cancellationSignal.isCanceled) { callback.onWriteCancelled(); return@thread }
                FileOutputStream(destination.fileDescriptor).use { it.write(pdf) }
                callback.onWriteFinished(arrayOf(PageRange.ALL_PAGES))
            } catch (e: Exception) { callback.onWriteFailed(e.message ?: "No se pudo imprimir") } }
        }
    }
    @Deprecated("Use Activity Result API")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == 100) { chooser?.onReceiveValue(if (resultCode == Activity.RESULT_OK && data?.data != null) arrayOf(data.data!!) else null); chooser = null }
        if (requestCode == 101) {
            val target = data?.data; val export = pendingExport; pendingExport = null
            if (resultCode == Activity.RESULT_OK && target != null && export != null) thread {
                try { val bytes = openDoc(export.first, export.second); contentResolver.openOutputStream(target)?.use { it.write(bytes) } ?: error("No se pudo guardar"); runOnUiThread { Toast.makeText(this, "Archivo guardado", Toast.LENGTH_SHORT).show() } }
                catch (e: Exception) { runOnUiThread { Toast.makeText(this, e.message ?: "No se pudo guardar", Toast.LENGTH_LONG).show() } }
            }
        }
    }
    override fun onDestroy() { destroyed = true; if (::web.isInitialized) web.destroy(); super.onDestroy() }
}
