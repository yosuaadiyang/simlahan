plugins { kotlin("jvm") }
val appSources by tasks.registering(Sync::class) {
    from("../app/src/main/java") {
        include("**/Models.kt", "**/NativePayload.kt", "**/ApiClient.kt", "**/NativeGeo.kt", "**/NativeTiles.kt", "**/NativeChartData.kt")
    }
    into(layout.buildDirectory.dir("generated/appSources"))
}
kotlin {
    jvmToolchain(21)
    sourceSets {
        main {
            kotlin.srcDir(appSources.map { it.destinationDir })
        }
        test {
            kotlin.srcDir("../app/src/test/java")
            kotlin.include("**/ServerAddressTest.kt", "**/NativePayloadTest.kt", "**/NativeApiNetworkTest.kt", "**/NativeGeoTest.kt", "**/NativeTilesTest.kt", "**/NativeChartDataTest.kt")
        }
    }
}
tasks.named("compileKotlin") { dependsOn(appSources) }
sourceSets.named("test") { resources.srcDir("../../contracts") }
tasks.test {
    jvmArgs("--add-modules", "jdk.httpserver")
    systemProperty("http.nonProxyHosts", "localhost|127.*")
    systemProperty("http.proxyHost", "")
    systemProperty("https.proxyHost", "")
}
dependencies {
    implementation("org.json:json:20250517")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-core:1.10.2")
    testImplementation("junit:junit:4.13.2")
}
