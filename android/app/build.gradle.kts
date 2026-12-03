plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
    id("org.jetbrains.kotlin.plugin.compose")
    id("com.chaquo.python")
}
android {
    namespace = "com.copito.ia"
    compileSdk = 35
    defaultConfig {
        val sideBySide = project.hasProperty("a01SideBySide")
        applicationId = if (sideBySide) "com.copito.ia.a01" else "com.copito.ia"
        manifestPlaceholders["appLabel"] = if (sideBySide) "Copito IA A01" else "Copito IA"
        minSdk = 24
        targetSdk = 35
        versionCode = 3
        versionName = "1.2"
        ndk { abiFilters += if (project.hasProperty("emulatorBuild")) listOf("x86_64") else listOf("armeabi-v7a") }
    }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    buildFeatures { compose = true }
}
chaquopy {
    defaultConfig {
        version = "3.11"
        buildPython("python3.11")
        extractPackages("copito")
        pip {
            install("fastapi==0.103.2")
            install("pydantic==1.10.24")
            install("uvicorn==0.30.6")
            install("python-multipart==0.0.20")
            install("Pillow==11.0.0")
            install("reportlab==4.2.5")
            install("python-docx==1.1.2")
            install("lxml==5.3.0")
            install("httpx==0.27.2")
        }
    }
}
dependencies {
    implementation(platform("androidx.compose:compose-bom:2024.12.01"))
    implementation("androidx.activity:activity-compose:1.9.3")
    implementation("androidx.compose.material3:material3")
    implementation("androidx.compose.ui:ui")
    implementation("com.google.mlkit:text-recognition:16.0.1")
}
