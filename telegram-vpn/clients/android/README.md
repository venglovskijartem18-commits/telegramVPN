# TelegramVPN Android Client

Android-клієнт на базі WireGuard Android Library.

## Структура проєкту

```
android/
├── app/
│   ├── src/main/
│   │   ├── java/com/telegramvpn/
│   │   │   ├── MainActivity.kt
│   │   │   ├── VPNService.kt
│   │   │   ├── ApiClient.kt
│   │   │   └── ui/
│   │   │       ├── ConnectScreen.kt
│   │   │       └── StatsScreen.kt
│   │   ├── res/
│   │   │   ├── values/strings.xml
│   │   │   └── values-uk/strings.xml
│   │   └── AndroidManifest.xml
│   └── build.gradle.kts
└── build.gradle.kts
```

## Збірка

1. Встановіть Android Studio
2. Відкрийте папку `clients/android`
3. Додайте `local.properties` з шляхом до Android SDK
4. Зберіть APK: `./gradlew assembleRelease`

## Функції

- Підключення однією кнопкою через WireGuard VpnService
- Автоматичний вибір найшвидшого сервера
- Kill Switch через `setBlocking(true)`
- Захист DNS через `addDnsServer("1.1.1.1")`
- Автоперепідключення через ConnectivityManager NetworkCallback
- Статистика трафіку та пінгу
- Авторизація через Telegram Login Widget (WebView)
- Темний UI у стилі Telegram (Material 3 Dark)

## API інтеграція

```kotlin
// ApiClient.kt
class ApiClient(private val token: String) {
    private val baseUrl = BuildConfig.API_URL

    suspend fun getFastestServer(): Server =
        client.get("$baseUrl/api/v1/vpn/servers/fastest") {
            header("Authorization", "Bearer $token")
        }.body()

    suspend fun createDevice(name: String): Device =
        client.post("$baseUrl/api/v1/vpn/devices") {
            header("Authorization", "Bearer $token")
            setBody(DeviceCreate(name, "android"))
        }.body()

    suspend fun getConfig(deviceId: Int): WireGuardConfig =
        client.get("$baseUrl/api/v1/vpn/devices/$deviceId/config") {
            header("Authorization", "Bearer $token")
        }.body()
}
```

## Gradle dependencies

```kotlin
dependencies {
    implementation("com.wireguard.android:tunnel:1.0.20230706")
    implementation("io.ktor:ktor-client-android:2.3.12")
    implementation("androidx.compose.material3:material3:1.3.1")
    implementation("androidx.compose.ui:ui:1.7.6")
}
```

Для повної збірки Android-проєкту потрібен Android Studio. Backend API вже готовий для інтеграції.
