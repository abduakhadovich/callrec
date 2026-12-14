plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "uz.callrec.mobile"
    compileSdk = 35

    defaultConfig {
        applicationId = "uz.callrec.mobile"
        minSdk = 26          // Android 8.0+
        targetSdk = 35
        versionCode = 1
        versionName = "0.1.0"
    }

    buildFeatures {
        buildConfig = true
    }

    buildTypes {
        debug {
            // Sinov uchun: shu kompyuterdagi server (mahalliy Wi-Fi). Release'da ishlatilmaydi.
            buildConfigField("String", "DEV_SERVER", "\"http://192.168.0.172:8000\"")
        }
        release {
            isMinifyEnabled = false
            buildConfigField("String", "DEV_SERVER", "\"\"")
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
    kotlinOptions {
        jvmTarget = "17"
    }
}

dependencies {
    implementation("androidx.core:core-ktx:1.13.1")
    implementation("androidx.appcompat:appcompat:1.7.0")
    implementation("androidx.work:work-runtime-ktx:2.9.1")
    implementation("androidx.security:security-crypto:1.1.0-alpha06")
    implementation("com.squareup.okhttp3:okhttp:4.12.0")
}
