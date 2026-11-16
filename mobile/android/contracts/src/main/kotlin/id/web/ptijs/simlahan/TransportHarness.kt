package id.web.ptijs.simlahan

/** In-memory storage for JVM HTTP tests; this does not test AndroidKeyStore. */
class SecureStore {
    private val values = mutableMapOf<String, String>()
    @Synchronized fun owner(): String = values["owner"].orEmpty()
    @Synchronized fun get(name: String): String? = values[name]
    @Synchronized fun put(name: String, value: String) { values[name] = value }
    @Synchronized fun setSession(access: String, refresh: String, owner: String) {
        values["access"] = access; values["refresh"] = refresh; values["owner"] = owner
    }
    @Synchronized fun clearCredentials() { values.remove("access"); values.remove("refresh") }
    @Synchronized fun clear() { values.clear() }
}
object BuildConfig {
    const val DEBUG = true
    const val DEFAULT_SERVER = "https://rempang.ptijs.web.id"
}
