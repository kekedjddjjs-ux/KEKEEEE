package com.copito.ia

import android.content.Context
import android.graphics.Bitmap
import android.graphics.Color
import android.graphics.pdf.PdfRenderer
import android.os.ParcelFileDescriptor
import java.io.ByteArrayOutputStream
import java.io.File

/** Uses Android's PDF renderer in place of the Linux-only PyMuPDF dependency. */
object PdfBridge {
    lateinit var context: Context
    private fun <T> withPage(bytes: ByteArray, block: (PdfRenderer.Page) -> T): T {
        val file = File.createTempFile("copito-pdf-", ".pdf", context.cacheDir)
        try {
            file.writeBytes(bytes)
            ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY).use { fd ->
                PdfRenderer(fd).use { renderer ->
                    require(renderer.pageCount > 0) { "PDF vacío" }
                    renderer.openPage(0).use { return block(it) }
                }
            }
        } finally { file.delete() }
    }
    @JvmStatic fun pageSize(bytes: ByteArray): String = withPage(bytes) { "[${it.width},${it.height}]" }
    @JvmStatic fun render(bytes: ByteArray, x: Double, y: Double): ByteArray = withPage(bytes) { page ->
        val width = (page.width * x).toInt().coerceAtLeast(1)
        val height = (page.height * y).toInt().coerceAtLeast(1)
        require(width.toLong() * height <= 40_000_000) { "PDF demasiado grande" }
        val bitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        try {
            bitmap.eraseColor(Color.WHITE)
            page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_PRINT)
            ByteArrayOutputStream().use { out -> bitmap.compress(Bitmap.CompressFormat.PNG, 100, out); out.toByteArray() }
        } finally { bitmap.recycle() }
    }
}
