package ru.dexp.launcher

import android.app.Activity
import android.os.Bundle
import android.content.Intent
import android.graphics.Color
import android.graphics.drawable.GradientDrawable
import android.view.Gravity
import android.widget.*

class MainActivity : Activity() {
    private fun dp(n: Int) = (n * resources.displayMetrics.density).toInt()
    private fun tile(label: String, action: () -> Unit): Button {
        return Button(this).apply {
            text = label
            isAllCaps = false
            textSize = 18f
            setTextColor(Color.WHITE)
            isFocusable = true
            setPadding(dp(16), dp(8), dp(16), dp(8))
            fun paint(focused: Boolean) {
                background = GradientDrawable().apply {
                    cornerRadius = dp(14).toFloat()
                    setColor(if (focused) Color.rgb(75, 90, 120) else Color.rgb(35, 40, 52))
                    if (focused) setStroke(dp(2), Color.WHITE)
                }
            }
            paint(false)
            setOnFocusChangeListener { _, focused -> paint(focused) }
            setOnClickListener { action() }
        }
    }
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        render()
    }
    override fun onResume() {
        super.onResume()
        render()
    }
    private fun render() {
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(32), dp(24), dp(32), dp(24))
            setBackgroundColor(Color.rgb(14, 18, 27))
        }
        fun heading(label: String, size: Float) {
            root.addView(TextView(this).apply {
                text = label
                textSize = size
                setTextColor(Color.WHITE)
                setPadding(0, dp(12), 0, dp(12))
            })
        }
        heading("Главная", 34f)
        val bar = LinearLayout(this)
        bar.addView(tile("Магазин приложений") {
            val intent = packageManager.getLaunchIntentForPackage("com.android.vending")
            if (intent != null) startActivity(intent)
            else Toast.makeText(this, "Google Play не установлен", Toast.LENGTH_SHORT).show()
        })
        bar.addView(tile("Настройки") {
            startActivity(Intent(android.provider.Settings.ACTION_SETTINGS))
        })
        root.addView(bar)
        heading("Мои приложения", 24f)
        val scroll = ScrollView(this)
        val grid = GridLayout(this).apply { columnCount = 4 }
        val categories = listOf(Intent.CATEGORY_LEANBACK_LAUNCHER, Intent.CATEGORY_LAUNCHER)
        val apps = categories.flatMap { category ->
            packageManager.queryIntentActivities(Intent(Intent.ACTION_MAIN).addCategory(category), 0)
        }.filter { it.activityInfo.packageName != packageName }
            .distinctBy { it.activityInfo.packageName }
            .sortedBy { it.loadLabel(packageManager).toString().lowercase() }
        apps.forEach { app ->
            val pkg = app.activityInfo.packageName
            val button = tile(app.loadLabel(packageManager).toString()) {
                val launch = packageManager.getLeanbackLaunchIntentForPackage(pkg)
                    ?: packageManager.getLaunchIntentForPackage(pkg)
                if (launch != null) startActivity(launch)
            }
            val params = GridLayout.LayoutParams().apply {
                width = dp(150)
                height = dp(86)
                setMargins(dp(5), dp(5), dp(5), dp(5))
            }
            grid.addView(button, params)
        }
        scroll.addView(grid)
        root.addView(scroll, LinearLayout.LayoutParams(-1, 0, 1f))
        setContentView(root)
    }
}
