package id.web.ptijs.simlahan

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import org.json.JSONObject
import java.security.MessageDigest

/** Tokens and drafts are encrypted with a non-exportable device key. */
class SecureStore(context: Context) {
    private val preferences = context.getSharedPreferences("simlahan-private", Context.MODE_PRIVATE)
    private val alias = "simlahan-session-v1"
    private fun key(): SecretKey {
        val store = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (store.getKey(alias, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply {
            init(KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
        }.generateKey()
    }
    private fun digest(value: String) = MessageDigest.getInstance("SHA-256").digest(value.toByteArray()).joinToString("") { "%02x".format(it) }
    private fun namespace(): String = "scope:" + digest(connection().optString("owner", "anonymous")) + ":"
    private fun connection(): JSONObject = try { JSONObject(read("connection") ?: "{}") } catch (_: Exception) { JSONObject() }
    @Synchronized private fun write(name: String, value: String) {
        val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, key()) }
        val encoded = Base64.encodeToString(cipher.iv + cipher.doFinal(value.toByteArray(Charsets.UTF_8)), Base64.NO_WRAP)
        check(preferences.edit().putString(name, encoded).commit()) { "Penyimpanan perangkat gagal." }
    }
    @Synchronized private fun read(name: String): String? {
        val encoded = preferences.getString(name, null) ?: return null
        return try {
            val data = Base64.decode(encoded, Base64.NO_WRAP)
            val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.DECRYPT_MODE, key(), GCMParameterSpec(128, data.copyOfRange(0, 12))) }
            String(cipher.doFinal(data.copyOfRange(12, data.size)), Charsets.UTF_8)
        } catch (_: Exception) { preferences.edit().remove(name).commit(); null }
    }
    @Synchronized fun setSession(access: String, refresh: String, owner: String) {
        write("connection", JSONObject().put("access", access).put("refresh", refresh).put("owner", owner).toString())
    }
    @Synchronized fun owner(): String = connection().optString("owner")
    @Synchronized fun clearCredentials() {
        write("connection", JSONObject().put("owner", connection().optString("owner", "anonymous")).toString())
    }
    @Synchronized fun put(name: String, value: String) { require(name !in setOf("access", "refresh")); write(namespace()+digest(name), value) }
    @Synchronized fun get(name: String): String? = if (name in setOf("access", "refresh")) connection().optString(name).takeIf { it.isNotBlank() } else read(namespace()+digest(name))
    @Synchronized fun remove(name: String) { preferences.edit().remove(namespace()+digest(name)).commit() }
    @Synchronized fun clear() {
        val prefix = namespace()
        val edit = preferences.edit().remove("connection")
        preferences.all.keys.filter { it.startsWith(prefix) }.forEach { edit.remove(it) }
        edit.commit()
    }
}
