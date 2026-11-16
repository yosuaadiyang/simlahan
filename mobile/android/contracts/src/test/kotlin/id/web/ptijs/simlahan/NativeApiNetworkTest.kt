package id.web.ptijs.simlahan

import android.content.Context
import com.sun.net.httpserver.HttpExchange
import com.sun.net.httpserver.HttpServer
import java.net.InetSocketAddress
import java.nio.file.Files
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import kotlinx.coroutines.*
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class NativeApiNetworkTest {
    private class Server(handler: (HttpExchange) -> Unit) : AutoCloseable {
        private val executor = Executors.newCachedThreadPool()
        private val server = HttpServer.create(InetSocketAddress("127.0.0.1", 0), 0).apply {
            createContext("/") { exchange -> try { handler(exchange) } finally { exchange.close() } }
            this.executor = this@Server.executor
            start()
        }
        val origin: String get() = "http://127.0.0.1:${server.address.port}"
        override fun close() { server.stop(0); executor.shutdownNow() }
    }
    private fun reply(exchange: HttpExchange, status: Int, body: String) {
        val data = body.toByteArray()
        exchange.responseHeaders.add("Content-Type", "application/json")
        exchange.sendResponseHeaders(status, data.size.toLong())
        exchange.responseBody.use { it.write(data) }
    }
    private fun tokens(access: String, refresh: String) = JSONObject().put("access", access).put("refresh", refresh).put("user", JSONObject().put("id", 1))

    @Test fun htmlResponseCannotBeReportedAsSuccessfulAPIWrite() = runBlocking {
        val directory = Files.createTempDirectory("native-transport-").toFile()
        try {
            Server { exchange -> reply(exchange, 200, "<html>Wrong backend</html>") }.use { server ->
                val api = ApiClient(Context(directory), SecureStore()); api.server = server.origin
                val error = runCatching { api.call("workflow/", "POST", JSONObject(), authenticated = false) }.exceptionOrNull()
                assertTrue(error is ApiException); assertEquals(502, (error as ApiException).status)
            }
        } finally { directory.deleteRecursively() }
    }

    @Test fun oldWorkflowCookieCannotEnterNewAccount() = runBlocking {
        supervisorScope {
            val started = CountDownLatch(1); val release = CountDownLatch(1)
            val receivedCookie = java.util.concurrent.atomic.AtomicReference<String>()
            val directory = Files.createTempDirectory("native-transport-").toFile()
            try {
                Server { exchange ->
                    if (exchange.requestURI.path.contains("workflow")) {
                        started.countDown(); check(release.await(5, TimeUnit.SECONDS))
                        exchange.responseHeaders.add("Set-Cookie", "sessionid=old-account; Path=/")
                    } else { receivedCookie.set(exchange.requestHeaders.getFirst("Cookie")) }
                    reply(exchange, 200, "{}")
                }.use { server ->
                    val store = SecureStore(); val api = ApiClient(Context(directory), store)
                    api.server = server.origin; api.rememberTokens(tokens("old-access", "old-refresh"))
                    val request = async(Dispatchers.IO) { api.call("workflow/") }
                    assertTrue(started.await(5, TimeUnit.SECONDS))
                    api.rememberTokens(tokens("new-access", "new-refresh").put("user", JSONObject().put("id", 2)))
                    release.countDown()
                    assertTrue(runCatching { request.await() }.exceptionOrNull() is IllegalStateException)
                    api.call("catalog/")
                    assertFalse(receivedCookie.get().orEmpty().contains("old-account"))
                }
            } finally { release.countDown(); directory.deleteRecursively() }
        }
    }

    @Test fun lateResponseCannotEnterAnotherServerContext() = runBlocking {
        supervisorScope {
            val started = CountDownLatch(1); val release = CountDownLatch(1); val unexpected = AtomicInteger()
            val directory = Files.createTempDirectory("native-transport-").toFile()
            try {
                Server { exchange -> started.countDown(); check(release.await(5, TimeUnit.SECONDS)); reply(exchange, 200, "{\"private\":\"old-account\"}") }.use { old ->
                    Server { exchange -> unexpected.incrementAndGet(); reply(exchange, 200, "{}") }.use { new ->
                        val store = SecureStore(); val api = ApiClient(Context(directory), store)
                        api.server = old.origin; api.rememberTokens(tokens("old-access", "old-refresh"))
                        val request = async(Dispatchers.IO) { api.call("catalog/") }
                        assertTrue(started.await(5, TimeUnit.SECONDS))
                        api.server = new.origin; release.countDown()
                        val error = runCatching { request.await() }.exceptionOrNull()
                        assertTrue(error is IllegalStateException)
                        assertNull(store.get("access")); assertEquals(0, unexpected.get())
                    }
                }
            } finally { release.countDown(); directory.deleteRecursively() }
        }
    }

    @Test fun oldRefreshFailureCannotEraseNewSession() = runBlocking {
        supervisorScope {
            val started = CountDownLatch(1); val release = CountDownLatch(1)
            val directory = Files.createTempDirectory("native-transport-").toFile()
            try {
                Server { exchange ->
                    if (exchange.requestURI.path.contains("auth/refresh")) { started.countDown(); check(release.await(5, TimeUnit.SECONDS)) }
                    reply(exchange, 401, "{}")
                }.use { server ->
                    val store = SecureStore(); val api = ApiClient(Context(directory), store)
                    api.server = server.origin; api.rememberTokens(tokens("old-access", "old-refresh"))
                    val request = async(Dispatchers.IO) { api.call("catalog/") }
                    assertTrue(started.await(5, TimeUnit.SECONDS))
                    api.rememberTokens(tokens("new-access", "new-refresh")); release.countDown()
                    assertTrue(runCatching { request.await() }.exceptionOrNull() is ApiException)
                    assertEquals("new-access", store.get("access")); assertEquals("new-refresh", store.get("refresh"))
                }
            } finally { release.countDown(); directory.deleteRecursively() }
        }
    }

    @Test fun refreshCannotSendOldTokenToNewServer() = runBlocking {
        supervisorScope {
            val started = CountDownLatch(1); val release = CountDownLatch(1); val unexpected = AtomicInteger()
            val directory = Files.createTempDirectory("native-transport-").toFile()
            try {
                Server { exchange ->
                    if (exchange.requestURI.path.contains("auth/refresh")) {
                        started.countDown(); check(release.await(5, TimeUnit.SECONDS))
                        reply(exchange, 200, tokens("stale-access", "stale-refresh").toString())
                    } else reply(exchange, 401, "{}")
                }.use { old ->
                    Server { exchange -> unexpected.incrementAndGet(); reply(exchange, 200, "{}") }.use { new ->
                        val store = SecureStore(); val api = ApiClient(Context(directory), store)
                        api.server = old.origin; api.rememberTokens(tokens("old-access", "old-refresh"))
                        val request = async(Dispatchers.IO) { api.call("catalog/") }
                        assertTrue(started.await(5, TimeUnit.SECONDS))
                        api.server = new.origin; release.countDown()
                        assertTrue(runCatching { request.await() }.exceptionOrNull() is IllegalStateException)
                        assertNull(store.get("access")); assertNull(store.get("refresh")); assertEquals(0, unexpected.get())
                    }
                }
            } finally { release.countDown(); directory.deleteRecursively() }
        }
    }
}
