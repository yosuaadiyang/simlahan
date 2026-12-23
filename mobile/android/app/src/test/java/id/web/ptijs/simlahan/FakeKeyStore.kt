package id.web.ptijs.simlahan

import java.io.InputStream
import java.io.OutputStream
import java.security.Key
import java.security.KeyStoreSpi
import java.security.Provider
import java.security.SecureRandom
import java.security.Security
import java.security.cert.Certificate
import java.security.spec.AlgorithmParameterSpec
import java.util.Collections
import java.util.Date
import java.util.Enumeration
import javax.crypto.KeyGenerator
import javax.crypto.KeyGeneratorSpi
import javax.crypto.SecretKey

/** Pengganti Android Keystore untuk Robolectric: satu kunci AES di memori, supaya SecureStore (draf) bisa diuji. */
object FakeKeyStore {
    private var key: SecretKey? = null
    fun install() { if (Security.getProvider("AndroidKeyStore") == null) Security.addProvider(FakeProvider()) }

    @Suppress("DEPRECATION")
    private class FakeProvider : Provider("AndroidKeyStore", 1.0, "uji") {
        init { put("KeyStore.AndroidKeyStore", Store::class.java.name); put("KeyGenerator.AES", Generator::class.java.name) }
    }
    class Generator : KeyGeneratorSpi() {
        override fun engineInit(random: SecureRandom?) = Unit
        override fun engineInit(params: AlgorithmParameterSpec?, random: SecureRandom?) = Unit
        override fun engineInit(size: Int, random: SecureRandom?) = Unit
        override fun engineGenerateKey(): SecretKey = KeyGenerator.getInstance("AES", Security.getProviders("KeyGenerator.AES").first { it.name != "AndroidKeyStore" }).apply { init(256) }.generateKey().also { key = it }
    }
    class Store : KeyStoreSpi() {
        override fun engineGetKey(alias: String?, password: CharArray?): Key? = key
        override fun engineContainsAlias(alias: String?) = key != null
        override fun engineIsKeyEntry(alias: String?) = key != null
        override fun engineSize() = if (key == null) 0 else 1
        override fun engineLoad(stream: InputStream?, password: CharArray?) = Unit
        override fun engineStore(stream: OutputStream?, password: CharArray?) = Unit
        override fun engineAliases(): Enumeration<String> = Collections.emptyEnumeration()
        override fun engineGetCertificateChain(alias: String?): Array<Certificate>? = null
        override fun engineGetCertificate(alias: String?): Certificate? = null
        override fun engineGetCreationDate(alias: String?): Date? = null
        override fun engineGetCertificateAlias(cert: Certificate?): String? = null
        override fun engineIsCertificateEntry(alias: String?) = false
        override fun engineSetKeyEntry(alias: String?, value: Key?, password: CharArray?, chain: Array<out Certificate>?) = Unit
        override fun engineSetKeyEntry(alias: String?, value: ByteArray?, chain: Array<out Certificate>?) = Unit
        override fun engineSetCertificateEntry(alias: String?, cert: Certificate?) = Unit
        override fun engineDeleteEntry(alias: String?) { key = null }
    }
}
