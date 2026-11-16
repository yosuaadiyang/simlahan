package android.content

import java.io.File

/** JVM transport harness only; never included in the Android app. */
class Context(val cacheDir: File) {
    companion object { const val MODE_PRIVATE = 0 }
    private val preferences = mutableMapOf<String, SharedPreferences>()
    @Synchronized fun getSharedPreferences(name: String, mode: Int): SharedPreferences = preferences.getOrPut(name) { SharedPreferences() }
}
class SharedPreferences {
    private val values = mutableMapOf<String, String>()
    @Synchronized fun getString(name: String, fallback: String?): String? = values[name] ?: fallback
    fun edit() = Editor(this)
    class Editor(private val target: SharedPreferences) {
        private val pending = mutableMapOf<String, String>()
        fun putString(name: String, value: String) = apply { pending[name] = value }
        fun commit(): Boolean = synchronized(target) { target.values.putAll(pending); true }
    }
}
