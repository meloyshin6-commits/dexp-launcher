package ru.dexp.launcher

import android.content.Context
import android.content.Intent
import android.net.Uri

object FilmCatalog {
    data class Film(val title: String, val year: String, val genre: String, val query: String)
    val films = listOf(
        Film("Интерстеллар", "2014", "Фантастика", "Интерстеллар"),
        Film("Дюна", "2021", "Фантастика", "Дюна 2021"),
        Film("Начало", "2010", "Триллер", "Начало 2010"),
        Film("Чебурашка", "2023", "Семейный", "Чебурашка 2023"),
        Film("Холоп", "2019", "Комедия", "Холоп 2019")
    )
    fun open(context: Context, film: Film) {
        val url = Uri.parse("https://www.kinopoisk.ru/index.php?kp_query=" + Uri.encode(film.query))
        try { context.startActivity(Intent(Intent.ACTION_VIEW, url)) }
        catch (_: Exception) {
            android.widget.Toast.makeText(context, "Нет приложения для открытия каталога", android.widget.Toast.LENGTH_SHORT).show()
        }
    }
}
