package ru.dexp.launcher

import android.app.Activity
import android.os.Bundle
import android.content.Intent
import android.net.Uri
import android.graphics.Color
import android.graphics.Rect
import android.graphics.Typeface
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.view.View
import android.view.ViewGroup
import android.widget.*

private class FocusAwareScrollView(context: android.content.Context) : ScrollView(context) {
    override fun requestChildRectangleOnScreen(
        child: View,
        rectangle: Rect,
        immediate: Boolean
    ): Boolean {
        val visibleRect = Rect(rectangle)
        offsetDescendantRectToMyCoords(child, visibleRect)
        // Ignore tiny focus-driven corrections while the focused item is already visible.
        if (visibleRect.top >= scrollY && visibleRect.bottom <= scrollY + height) return false
        return super.requestChildRectangleOnScreen(child, rectangle, immediate)
    }
}

class MainActivity : Activity() {
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private var signature = ""
    private fun label(value: String, size: Float) = TextView(this).apply {
        text = value
        textSize = size
        setTextColor(Color.WHITE)
        gravity = Gravity.CENTER_VERTICAL
    }
    private fun launch(pkg: String) {
        val intent = packageManager.getLeanbackLaunchIntentForPackage(pkg)
            ?: packageManager.getLaunchIntentForPackage(pkg)
        if (intent != null) startActivity(intent)
        else Toast.makeText(this, "Приложение не установлено", Toast.LENGTH_SHORT).show()
    }
    private fun store(query: String = "") {
        val uri = if (query.isEmpty()) Uri.parse("market://search?q=video")
            else Uri.parse("market://search?q=" + Uri.encode(query))
        try { startActivity(Intent(Intent.ACTION_VIEW, uri).setPackage("com.android.vending")) }
        catch (_: Exception) { Toast.makeText(this, "Google Play недоступен", Toast.LENGTH_SHORT).show() }
    }
    private fun tile(name: String, color: Int, icon: android.graphics.drawable.Drawable? = null, action: () -> Unit): View {
        return LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER
            isFocusable = true
            isClickable = true
            setPadding(dp(8), dp(8), dp(8), dp(8))
            if (icon != null) addView(ImageView(this@MainActivity).apply {
                setImageDrawable(icon)
                scaleType = ImageView.ScaleType.FIT_CENTER
            }, LinearLayout.LayoutParams(dp(72), dp(72)))
            addView(label(name, 16f).apply {
                gravity = Gravity.CENTER
                maxLines = 2
                ellipsize = android.text.TextUtils.TruncateAt.END
            }, LinearLayout.LayoutParams(-1, -2))
            fun paint(focused: Boolean) {
                background = GradientDrawable().apply {
                    cornerRadius = dp(18).toFloat()
                    setColor(color)
                    if (focused) setStroke(dp(2), Color.WHITE)
                }
                elevation = if (focused) dp(10).toFloat() else 0f
                animate().cancel()
                animate().scaleX(if (focused) 1.035f else 1f)
                    .scaleY(if (focused) 1.035f else 1f)
                    .setDuration(180).start()
            }
            paint(false)
            setOnFocusChangeListener { _, focused -> paint(focused) }
            setOnClickListener { action() }
        }
    }
    private fun apps() = listOf(Intent.CATEGORY_LEANBACK_LAUNCHER, Intent.CATEGORY_LAUNCHER)
        .flatMap { packageManager.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(it), 0) }
        .filter { it.activityInfo.packageName != packageName }
        .distinctBy { it.activityInfo.packageName }
        .sortedBy { it.loadLabel(packageManager).toString().lowercase() }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        refresh(true)
    }
    override fun onResume() {
        super.onResume()
        refresh(false)
    }
    private fun refresh(force: Boolean) {
        val apps = apps()
        val current = apps.joinToString("|") { it.activityInfo.packageName }
        if (!force && signature == current) return
        signature = current
        val scroll = FocusAwareScrollView(this).apply {
            isFillViewport = true
            isSmoothScrollingEnabled = true
            isVerticalScrollBarEnabled = false
            clipChildren = false
            clipToPadding = false
            descendantFocusability = ViewGroup.FOCUS_AFTER_DESCENDANTS
        }
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            clipChildren = false
            clipToPadding = false
            setPadding(dp(36), dp(28), dp(36), dp(40))
            background = GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM,
                intArrayOf(Color.rgb(24, 25, 29), Color.rgb(7, 8, 11)))
        }
        scroll.addView(root)
        fun heading(name: String, size: Float = 23f) {
            root.addView(label(name, size).apply {
                setTypeface(null, Typeface.BOLD)
                setPadding(0, dp(14), 0, dp(8))
            })
        }
        fun row(): LinearLayout {
            val horizontal = HorizontalScrollView(this).apply {
                isHorizontalScrollBarEnabled = false
                isSmoothScrollingEnabled = true
                clipToPadding = false
                clipChildren = false
                overScrollMode = View.OVER_SCROLL_NEVER
                isFillViewport = false
            }
            val line = LinearLayout(this).apply {
                setPadding(dp(12), dp(12), dp(20), dp(16))
                clipChildren = false
                clipToPadding = false
            }
            horizontal.addView(line)
            root.addView(horizontal)
            return line
        }
        fun add(line: LinearLayout, view: View, width: Int = 150, height: Int = 90) {
            line.addView(view, LinearLayout.LayoutParams(dp(width), dp(height)).apply {
                setMargins(dp(6), dp(6), dp(6), dp(6))
            })
        }
        heading("Главная", 32f)
        val featured = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.BOTTOM
            isFocusable = true
            isClickable = true
            setPadding(dp(24), dp(18), dp(24), dp(20))
            background = GradientDrawable(
                GradientDrawable.Orientation.TL_BR,
                intArrayOf(Color.rgb(55, 57, 68), Color.rgb(17, 19, 25))
            ).apply { cornerRadius = dp(22).toFloat() }
            setOnFocusChangeListener { view, focused ->
                view.animate().cancel()
                view.animate().scaleX(if (focused) 1.015f else 1f)
                    .scaleY(if (focused) 1.015f else 1f).setDuration(160).start()
                elevation = if (focused) dp(8).toFloat() else 0f
            }
            setOnClickListener { FilmCatalog.open(this@MainActivity, FilmCatalog.films.first()) }
        }
        featured.addView(label("РЕКОМЕНДУЕМ", 13f).apply {
            setTextColor(Color.LTGRAY)
            setTypeface(null, Typeface.BOLD)
        })
        featured.addView(label("Интерстеллар", 29f).apply {
            setTypeface(null, Typeface.BOLD)
            setPadding(0, dp(5), 0, dp(3))
        })
        featured.addView(label("Фантастика  ·  2014", 15f).apply { setTextColor(Color.LTGRAY) })
        root.addView(featured, LinearLayout.LayoutParams(-1, dp(178)).apply {
            setMargins(0, dp(8), 0, dp(12))
        })
        val hero = row()
        add(hero, tile("Кино и сериалы", Color.rgb(42, 43, 49)) { store("кино и сериалы") }, 280, 120)
        add(hero, tile("Магазин приложений", Color.rgb(42, 43, 49)) { store() }, 200, 120)
        add(hero, tile("Настройки", Color.rgb(42, 43, 49)) {
            startActivity(Intent(android.provider.Settings.ACTION_SETTINGS))
        }, 160, 120)
        heading("Мои приложения")
        val installed = row()
        apps.forEach { app ->
            val pkg = app.activityInfo.packageName
            add(installed, tile(app.loadLabel(packageManager).toString(), Color.rgb(35, 36, 42),
                app.loadIcon(packageManager)) { launch(pkg) }, 160, 120)
        }
        heading("Фильмы и сериалы")
        val movies = row()
        FilmCatalog.films.forEach { film ->
            val card = tile(film.title + "\n" + film.year + " · " + film.genre,
                Color.rgb(32, 33, 39)) { FilmCatalog.open(this, film) } as LinearLayout
            val artwork = ImageView(this).apply {
                scaleType = ImageView.ScaleType.CENTER_CROP
                contentDescription = film.title
                setBackgroundColor(Color.rgb(23, 24, 29))
            }
            card.addView(artwork, 0, LinearLayout.LayoutParams(-1, 0, 1f))
            val url = getPreferences(MODE_PRIVATE).getString("poster_" + film.query, null) ?: when (film.year) {
                "2014" -> "https://image.tmdb.org/t/p/w342/gEU2QniE6E77NI6lCU6MxlNBvIx.jpg"
                "2021" -> "https://image.tmdb.org/t/p/w342/d5NXSklXo0qyIYkgV94XAgMIckC.jpg"
                "2010" -> "https://image.tmdb.org/t/p/w342/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg"
                else -> null
            }
            if (!url.isNullOrBlank()) PosterCache.load(this, url, artwork)
            add(movies, card, 190, 280)
        }
        heading("Онлайн-кинотеатры и видео")
        val services = row()
        listOf("Кинопоиск", "Иви", "Okko", "Wink", "KION", "VK Видео", "RUTUBE").forEachIndexed { i, name ->
            val colors = intArrayOf(0xff91401f.toInt(), 0xff702a50.toInt(), 0xff493478.toInt())
            add(services, tile(name, colors[i % colors.size]) { store(name) })
        }
        setContentView(scroll)
        if (force) hero.getChildAt(0)?.requestFocus()
    }
}
