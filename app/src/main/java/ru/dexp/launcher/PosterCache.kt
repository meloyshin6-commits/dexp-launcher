package ru.dexp.launcher

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.content.Context
import android.os.Handler
import android.os.Looper
import android.util.LruCache
import android.widget.ImageView
import java.net.URL
import java.net.HttpURLConnection
import java.util.concurrent.Executors
import java.security.MessageDigest
import java.io.FileOutputStream

object PosterCache {
    private val cache = object : LruCache<String, Bitmap>(8 * 1024 * 1024) {
        override fun sizeOf(key: String, value: Bitmap): Int = value.byteCount
    }
    private val worker = Executors.newFixedThreadPool(2)
    private val main = Handler(Looper.getMainLooper())

    fun load(context: Context, url: String, target: ImageView) {
        target.tag = url
        target.setImageDrawable(null)
        cache.get(url)?.let { target.setImageBitmap(it); return }
        val fileName = MessageDigest.getInstance("SHA-256")
            .digest(url.toByteArray()).joinToString("") { "%02x".format(it) } + ".jpg"
        val diskFile = java.io.File(context.cacheDir, fileName)
        if (diskFile.isFile && diskFile.length() in 1..(2L * 1024 * 1024)) {
            val diskBitmap = BitmapFactory.decodeFile(diskFile.absolutePath)
            if (diskBitmap != null) {
                cache.put(url, diskBitmap)
                target.setImageBitmap(diskBitmap)
                return
            }
        }
        if (!url.startsWith("https://")) return
        val reference = java.lang.ref.WeakReference(target)
        worker.execute {
            val bitmap = runCatching {
                val connection = URL(url).openConnection() as HttpURLConnection
                try {
                    connection.connectTimeout = 5000
                    connection.readTimeout = 5000
                    val bytes = connection.inputStream.use { stream ->
                        val output = java.io.ByteArrayOutputStream()
                        val buffer = ByteArray(8192)
                        while (true) {
                            val count = stream.read(buffer)
                            if (count < 0) break
                            if (output.size() + count > 2 * 1024 * 1024) error("Image too large")
                            output.write(buffer, 0, count)
                        }
                        output.toByteArray()
                    }
                    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
                    var sample = 1
                    while (bounds.outWidth / sample > 640 || bounds.outHeight / sample > 640) sample *= 2
                    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply {
                        inSampleSize = sample
                        inPreferredConfig = Bitmap.Config.RGB_565
                    })
                } finally { connection.disconnect() }
            }.getOrNull() ?: return@execute
            cache.put(url, bitmap)
            runCatching {
                val temp = java.io.File(context.cacheDir, fileName + ".tmp")
                FileOutputStream(temp).use { out -> bitmap.compress(Bitmap.CompressFormat.JPEG, 88, out) }
                if (!temp.renameTo(diskFile)) temp.delete()
            }
            main.post { reference.get()?.let { if (it.tag == url) it.setImageBitmap(bitmap) } }
        }
    }
}
