package app.nexo.launcher

import android.app.Activity
import android.app.ActivityManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.SharedPreferences
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.drawable.Drawable
import android.os.BatteryManager
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.os.StatFs
import android.os.SystemClock
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebView
import android.webkit.WebViewClient
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.security.KeyStore
import java.text.Collator
import java.util.Locale
import java.util.concurrent.Executors
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/**
 * Nexo Launcher: ana ekranın yerine geçen, Nexo arayüzünü (assets) bir WebView'da gösteren tek ekranlı uygulama.
 * Sayfa yalnızca https://nexo.local adresinden uygulamanın kendi dosyalarını yükler; başka hiçbir siteye çıkamaz.
 * Dışarıyla tek bağ, aşağıdaki Bridge'dir (uygulama listesi, uygulama açma, sistem bilgisi, Claude API çağrısı).
 */
class MainActivity : Activity() {
    private lateinit var web: WebView
    private lateinit var prefs: SharedPreferences
    private val io = Executors.newCachedThreadPool()
    @Volatile private var appsCache: String? = null

    private val pkgReceiver = object : BroadcastReceiver() {
        override fun onReceive(c: Context?, i: Intent?) { appsCache = null }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = getSharedPreferences("nexo_secure", MODE_PRIVATE)
        web = WebView(this)
        setContentView(web)

        val s = web.settings
        s.javaScriptEnabled = true
        s.domStorageEnabled = true
        s.allowFileAccess = false
        s.allowContentAccess = false
        s.setSupportZoom(false)
        s.mediaPlaybackRequiresUserGesture = false
        web.setBackgroundColor(0xFF0B0F17.toInt())
        web.overScrollMode = WebView.OVER_SCROLL_NEVER
        web.isLongClickable = false
        web.setOnLongClickListener { true }
        web.addJavascriptInterface(Bridge(), "NexoAndroid")
        web.webViewClient = object : WebViewClient() {
            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse? =
                serve(request)

            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean = true
        }
        web.loadUrl("https://$HOST/index.html")

        val f = IntentFilter().apply {
            addAction(Intent.ACTION_PACKAGE_ADDED)
            addAction(Intent.ACTION_PACKAGE_REMOVED)
            addAction(Intent.ACTION_PACKAGE_REPLACED)
            addDataScheme("package")
        }
        registerReceiver(pkgReceiver, f)
    }

    override fun onDestroy() {
        try { unregisterReceiver(pkgReceiver) } catch (e: Exception) { }
        super.onDestroy()
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        if (intent.hasCategory(Intent.CATEGORY_HOME)) goHome()
    }

    @Deprecated("Ana ekranda geri tuşu pencereleri kapatır")
    override fun onBackPressed() { goHome() }

    private fun goHome() {
        web.evaluateJavascript("window.dispatchEvent(new Event('nexo-home'))", null)
    }

    // ---------- yerel dosyalar: https://nexo.local/* -> assets ----------
    private fun serve(req: WebResourceRequest): WebResourceResponse {
        val url = req.url
        if (url.host != HOST || url.scheme != "https") return blocked()
        var path = url.path ?: "/"
        if (path == "/") path = "/index.html"
        if (path.startsWith("/api/")) return blocked() // /api/* sayfadaki JS tarafından karşılanır
        val name = path.removePrefix("/")
        if (name.contains("..") || name.contains("/")) return blocked()
        val mime = when (name.substringAfterLast('.', "")) {
            "html" -> "text/html"
            "css" -> "text/css"
            "js" -> "application/javascript"
            else -> return blocked()
        }
        return try {
            val data = assets.open(name).use { it.readBytes() }
            WebResourceResponse(mime, "utf-8", 200, "OK", HEADERS, ByteArrayInputStream(data))
        } catch (e: Exception) {
            WebResourceResponse("text/plain", "utf-8", 404, "Not Found", HEADERS, ByteArrayInputStream(ByteArray(0)))
        }
    }

    private fun blocked() =
        WebResourceResponse("text/plain", "utf-8", 403, "Blocked", HEADERS, ByteArrayInputStream(ByteArray(0)))

    // ---------- API anahtarı: Android Keystore ile şifreli ----------
    private fun secretKey(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(KEY_ALIAS, null) as? SecretKey)?.let { return it }
        val g = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore")
        g.init(
            KeyGenParameterSpec.Builder(KEY_ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build()
        )
        return g.generateKey()
    }

    private fun saveApiKey(plain: String) {
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.ENCRYPT_MODE, secretKey())
        val blob = c.iv + c.doFinal(plain.toByteArray(Charsets.UTF_8))
        prefs.edit().putString("k", Base64.encodeToString(blob, Base64.NO_WRAP)).apply()
    }

    private fun loadApiKey(): String? = try {
        val raw = Base64.decode(prefs.getString("k", null) ?: return null, Base64.NO_WRAP)
        val c = Cipher.getInstance("AES/GCM/NoPadding")
        c.init(Cipher.DECRYPT_MODE, secretKey(), GCMParameterSpec(128, raw.copyOfRange(0, 12)))
        String(c.doFinal(raw, 12, raw.size - 12), Charsets.UTF_8)
    } catch (e: Exception) {
        null
    }

    // ---------- uygulama listesi ----------
    private fun iconPng(d: Drawable): String {
        val size = 72
        val bmp = Bitmap.createBitmap(size, size, Bitmap.Config.ARGB_8888)
        val cv = Canvas(bmp)
        d.setBounds(0, 0, size, size)
        d.draw(cv)
        val out = ByteArrayOutputStream()
        bmp.compress(Bitmap.CompressFormat.PNG, 100, out)
        bmp.recycle()
        return "data:image/png;base64," + Base64.encodeToString(out.toByteArray(), Base64.NO_WRAP)
    }

    private fun buildApps(): String {
        val pm = packageManager
        val q = Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
        val col = Collator.getInstance(Locale("tr", "TR"))
        val list = pm.queryIntentActivities(q, 0)
            .filter { it.activityInfo.packageName != packageName }
            .map { Pair(it.loadLabel(pm).toString(), it) }
            .sortedWith(Comparator { a, b -> col.compare(a.first, b.first) })
        val arr = JSONArray()
        val seen = HashSet<String>()
        for ((label, ri) in list) {
            val pkg = ri.activityInfo.packageName
            if (!seen.add(pkg)) continue
            val o = JSONObject().put("id", pkg).put("name", label)
            try { o.put("icon", iconPng(ri.loadIcon(pm))) } catch (e: Exception) { o.put("icon", "") }
            arr.put(o)
        }
        return arr.toString()
    }

    inner class Bridge {
        @JavascriptInterface
        fun apps(): String {
            appsCache?.let { return it }
            val r = try { buildApps() } catch (e: Exception) { "[]" }
            appsCache = r
            return r
        }

        @JavascriptInterface
        fun launch(pkg: String): String {
            val intent = packageManager.getLaunchIntentForPackage(pkg) ?: return "false"
            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED)
            runOnUiThread { try { startActivity(intent) } catch (e: Exception) { } }
            return "true"
        }

        @JavascriptInterface
        fun info(): String {
            val o = JSONObject()
            o.put("model", (Build.MANUFACTURER + " " + Build.MODEL).trim())
            o.put("android", Build.VERSION.RELEASE)
            try {
                val bm = getSystemService(Context.BATTERY_SERVICE) as BatteryManager
                o.put("battery", bm.getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY))
                val st = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                val status = st?.getIntExtra(BatteryManager.EXTRA_STATUS, -1) ?: -1
                o.put("charging", status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL)
            } catch (e: Exception) { o.put("battery", -1) }
            try {
                val mi = ActivityManager.MemoryInfo()
                (getSystemService(Context.ACTIVITY_SERVICE) as ActivityManager).getMemoryInfo(mi)
                o.put("mem_total", mi.totalMem).put("mem_avail", mi.availMem)
            } catch (e: Exception) { }
            try {
                val sf = StatFs(Environment.getDataDirectory().path)
                o.put("disk_total", sf.totalBytes).put("disk_free", sf.availableBytes)
            } catch (e: Exception) { }
            o.put("uptime_s", SystemClock.elapsedRealtime() / 1000)
            return o.toString()
        }

        @JavascriptInterface
        fun hasKey(): String = (loadApiKey() != null).toString()

        @JavascriptInterface
        fun setKey(key: String) {
            val k = key.trim()
            if (k.length in 10..300) saveApiKey(k)
        }

        @JavascriptInterface
        fun clearKey() { prefs.edit().remove("k").apply() }

        /** Claude API çağrısı. Anahtar JS'e hiç verilmez; yalnızca bilinen alanlar iletilir. */
        @JavascriptInterface
        fun claude(id: Int, body: String) {
            io.execute {
                var status = 0
                var text = ""
                try {
                    val key = loadApiKey() ?: throw IllegalStateException("anahtar yok")
                    if (body.length > 200_000) throw IllegalArgumentException("çok büyük")
                    val src = JSONObject(body)
                    val send = JSONObject()
                    for (k in listOf("model", "max_tokens", "system", "tools", "messages")) if (src.has(k)) send.put(k, src.get(k))
                    val c = URL("https://api.anthropic.com/v1/messages").openConnection() as HttpURLConnection
                    c.requestMethod = "POST"
                    c.connectTimeout = 15_000
                    c.readTimeout = 45_000
                    c.doOutput = true
                    c.setRequestProperty("x-api-key", key)
                    c.setRequestProperty("anthropic-version", "2023-06-01")
                    c.setRequestProperty("content-type", "application/json")
                    c.outputStream.use { it.write(send.toString().toByteArray(Charsets.UTF_8)) }
                    status = c.responseCode
                    val st = if (status in 200..299) c.inputStream else c.errorStream
                    text = st?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
                    c.disconnect()
                } catch (e: Exception) {
                    status = 0
                }
                val js = "window.__nexoHttp($id,$status,${JSONObject.quote(text)})"
                runOnUiThread { web.evaluateJavascript(js, null) }
            }
        }
    }

    companion object {
        const val HOST = "nexo.local"
        const val KEY_ALIAS = "nexo_api"
        val HEADERS = mapOf(
            "Content-Security-Policy" to "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:",
            "X-Content-Type-Options" to "nosniff",
            "Cache-Control" to "no-store",
        )
    }
}
