import java.util.Properties

plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
}

// Release signing comes from mobile/android/keystore.properties (gitignored) or
// SIMLAHAN_* environment variables (CI secrets). Without them the release
// outputs stay unsigned; no key material is ever committed.
val signingProperties = Properties().apply {
    val source = rootProject.file("keystore.properties")
    if (source.isFile) source.inputStream().use { load(it) }
}
fun signingValue(property: String, environment: String): String? =
    (signingProperties.getProperty(property) ?: System.getenv(environment))?.takeIf { it.isNotBlank() }
val releaseStoreFile = signingValue("storeFile", "SIMLAHAN_UPLOAD_STORE_FILE")

android {
    namespace = "id.web.ptijs.simlahan"
    compileSdk = 36
    buildToolsVersion = "36.0.0"
    defaultConfig {
        applicationId = "id.web.ptijs.simlahan"
        minSdk = 26
        targetSdk = 36
        // Every store upload needs a higher code: -Psimlahan.versionCode=N.
        versionCode = (findProperty("simlahan.versionCode") as String?)?.toInt() ?: 16
        versionName = (findProperty("simlahan.versionName") as String?) ?: "1.1.0"
        buildConfigField("String", "DEFAULT_SERVER", "\"https://rempang.ptijs.web.id\"")
    }
    buildFeatures { compose = true; buildConfig = true }
    testOptions { unitTests.isIncludeAndroidResources = true }
    sourceSets.getByName("test").resources.srcDir("../../contracts")
    compileOptions { sourceCompatibility = JavaVersion.VERSION_21; targetCompatibility = JavaVersion.VERSION_21 }
    kotlinOptions { jvmTarget = "21" }
    signingConfigs {
        if (releaseStoreFile != null) {
            create("release") {
                storeFile = rootProject.file(releaseStoreFile)
                storePassword = signingValue("storePassword", "SIMLAHAN_UPLOAD_STORE_PASSWORD")
                keyAlias = signingValue("keyAlias", "SIMLAHAN_UPLOAD_KEY_ALIAS")
                keyPassword = signingValue("keyPassword", "SIMLAHAN_UPLOAD_KEY_PASSWORD")
            }
        }
    }
    buildTypes {
        release {
            if (releaseStoreFile != null) signingConfig = signingConfigs.getByName("release")
            isMinifyEnabled = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
        }
    }
}
dependencies {
    implementation(platform("androidx.compose:compose-bom:2025.11.01"))
    implementation("androidx.activity:activity-compose:1.12.0")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.material:material-icons-extended")
    implementation("androidx.compose.ui:ui-tooling-preview")
    debugImplementation("androidx.compose.ui:ui-tooling")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.10.0")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.10.0")
    implementation("androidx.navigation3:navigation3-ui:1.0.1")
    implementation("androidx.core:core-ktx:1.17.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2")
    implementation("org.osmdroid:osmdroid-android:6.1.20")
    testImplementation("junit:junit:4.13.2")
    testImplementation("org.json:json:20250517")
    testImplementation("org.robolectric:robolectric:4.16.1")
    testImplementation("androidx.compose.ui:ui-test-junit4")
    testImplementation("androidx.test:core:1.7.0")
    debugImplementation("androidx.compose.ui:ui-test-manifest")
}

// Robolectric biasanya mengunduh android-all saat uji berjalan, tanpa cache dan tanpa ulang-coba,
// sehingga CI kadang gagal (IOException dari Maven Central). Unduh lewat Gradle (ter-cache, ada
// ulang-coba) lalu jalankan Robolectric dalam mode offline dari folder itu.
val robolectricAndroidAll: Configuration by configurations.creating { isTransitive = false }
dependencies { robolectricAndroidAll("org.robolectric:android-all-instrumented:15-robolectric-13954326-i7") }
val robolectricJars = tasks.register<Copy>("robolectricJars") {
    from(robolectricAndroidAll)
    into(layout.buildDirectory.dir("robolectric-jars"))
}
tasks.withType<Test>().configureEach {
    dependsOn(robolectricJars)
    val folder = layout.buildDirectory.dir("robolectric-jars").get().asFile.absolutePath
    systemProperty("robolectric.offline", "true")
    systemProperty("robolectric.dependency.dir", folder)
}
