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
        val imageEdition = project.hasProperty("imageEdition")
        require(!(sideBySide && imageEdition)) { "Select only one alternate package." }
        applicationId = when {
            imageEdition -> "com.copito.ia.images"
            sideBySide -> "com.copito.ia.a01"
            else -> "com.copito.ia"
        }
        manifestPlaceholders["appLabel"] = when {
            imageEdition -> "Copito IA Imágenes"
            sideBySide -> "Copito IA A01"
            else -> "Copito IA"
        }
        minSdk = 24
        targetSdk = 35
        versionCode = if (imageEdition) 4 else 3
        versionName = if (imageEdition) "1.3" else "1.2"
        ndk {
            abiFilters += when {
                project.hasProperty("emulatorBuild") -> listOf("x86_64")
                imageEdition -> listOf("armeabi-v7a", "arm64-v8a")
                else -> listOf("armeabi-v7a")
            }
        }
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
