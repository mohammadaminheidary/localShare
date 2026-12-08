# لینک دانلود دستی کتابخانه‌های LocalShare

این راهنما بر اساس وابستگی‌های فعلی پروژه نوشته شده است. برای اجرای سرور، فقط بخش **Python** لازم است. بخش‌های npm و Android برای توسعه یا ساخت اپ Android هستند.

> فایل‌های `.whl` مخصوص نسخهٔ Python، سیستم‌عامل و گاهی معماری پردازنده هستند. در صفحهٔ هر بسته، فایل مناسب Windows یا macOS و نسخهٔ Python خود را انتخاب کنید. اگر گزینهٔ Wheel موجود است، معمولاً آن را به فایل Source (`.tar.gz`) ترجیح دهید.

## ۱. کتابخانه‌های Python — اجرای LocalShare

## اجرای برنامه روی Windows 7 x64

Python 3.8 آخرین شاخهٔ سازگار با Windows 7 است. نصب‌کنندهٔ رسمی ۶۴ بیتی Python 3.8.10 در [`downloads/python-3.8.10-amd64.exe`](downloads/python-3.8.10-amd64.exe) و wheelهای مخصوص CPython 3.8/Windows x64 در [`downloads/windows7-python-3.8.10-x64`](downloads/windows7-python-3.8.10-x64) قرار دارند. دستور نصب خودکار در [`install_windows.bat`](install_windows.bat) و توضیحات در [راهنمای نصب Windows 7](downloads/windows7-python-3.8.10-x64/INSTALL_WINDOWS.md) است.

روی Windows 7 SP1، Python 3.8 به به‌روزرسانی KB2533623 نیاز دارد. نصب آفلاین برنامه پس از نصب این پیش‌نیاز انجام می‌شود. Python 3.8 در 2024 به پایان پشتیبانی رسیده است.

برای نصب Windows x64 و Python 3.13 روی نسخه‌های جدیدتر Windows، wheelهای آماده در [`downloads/windows-python-3.13-x64`](downloads/windows-python-3.13-x64) هستند. دستورهای آن در [راهنمای Python 3.13](downloads/windows-python-3.13-x64/INSTALL_WINDOWS.md) آمده است.

نصب‌کنندهٔ Windows x64 Python 3.13.17 نیز در [`downloads/python-3.13.17-amd64.exe`](downloads/python-3.13.17-amd64.exe) موجود است. از این نسخه برای Windowsهای جدیدتر استفاده کنید، نه Windows 7. [صفحهٔ رسمی Python 3.13.17](https://www.python.org/downloads/release/python-31317/)

صفحه‌های رسمی دانلود بسته‌ها در PyPI:

| بسته | کاربرد | دانلود |
|---|---|---|
| FastAPI | API و وب‌سرور برنامه | [PyPI: FastAPI](https://pypi.org/project/fastapi/#files) |
| Uvicorn | اجرای FastAPI؛ پروژه از گزینهٔ `standard` استفاده می‌کند | [PyPI: Uvicorn](https://pypi.org/project/uvicorn/#files) |
| python-multipart | دریافت فایل‌های آپلودشده | [PyPI: python-multipart](https://pypi.org/project/python-multipart/#files) |
| qrcode | ساخت QR جفت‌سازی؛ پروژه از گزینهٔ `pil` استفاده می‌کند | [PyPI: qrcode](https://pypi.org/project/qrcode/#files) |
| Pillow | ساخت تصویر QR؛ وابستگی گزینهٔ `qrcode[pil]` | [PyPI: Pillow](https://pypi.org/project/pillow/#files) |

این نسخه‌ها در [requirements.txt](backend/requirements.txt) به‌صورت بازه تعریف شده‌اند؛ نسخهٔ سازگار با Python را از بخش Files هر صفحه بگیرید. فقط دانلود همین پنج فایل کافی نیست: FastAPI، Uvicorn و Pillow وابستگی‌های دیگری هم دارند.

### روش پیشنهادی برای نصب آفلاین

روی رایانه‌ای که اینترنت دارد، در پوشهٔ پروژه و با همان سیستم‌عامل و نسخهٔ Python رایانهٔ مقصد اجرا کنید. `pip download` فایل‌های اصلی و تمام وابستگی‌های لازم را در پوشهٔ `wheelhouse` ذخیره می‌کند:

**Windows PowerShell:**

```powershell
python -m pip download -r backend\requirements.txt -d wheelhouse
```

برای داشتن ابزار تست هم این دستور را اجرا کنید:

```powershell
python -m pip download -r backend\requirements-dev.txt -d wheelhouse
```

پوشهٔ `wheelhouse` را به رایانهٔ بدون اینترنت منتقل کنید. سپس از ریشهٔ پروژه نصب کنید:

```powershell
python -m pip install --no-index --find-links=wheelhouse -r backend\requirements.txt
```

برای نصب ابزار تست:

```powershell
python -m pip install --no-index --find-links=wheelhouse -r backend\requirements-dev.txt
```

**macOS:** همان دستورها را با جداکنندهٔ مسیر `/` اجرا کنید:

```sh
python3 -m pip download -r backend/requirements.txt -d wheelhouse
python3 -m pip install --no-index --find-links=wheelhouse -r backend/requirements.txt
```

برای دانلود دستی تک‌تک فایل‌ها، همهٔ Wheelهای مناسب را از لینک‌های PyPI بالا در `wheelhouse` بگذارید؛ دستور نصب آفلاین را با همان مسیر اجرا کنید. اگر `pip` اعلام کرد بسته‌ای پیدا نشده، یکی از وابستگی‌های زنجیره‌ای جا افتاده است؛ روش `pip download` این مشکل را برطرف می‌کند.

## ۲. استایل Frontend و فونت

استایل داشبورد با CSS معمولی در [frontend/css/app.css](frontend/css/app.css) نوشته شده است. برای اجرا یا ویرایش استایل‌ها نیازی به ابزار CSS، Node.js، npm یا مرحلهٔ build نیست. فونت Vazirmatn نیز به‌صورت فایل محلی در [frontend/assets/fonts](frontend/assets/fonts) قرار دارد.

Node.js فقط برای اجرای تست‌های JavaScript لازم است؛ این تست‌ها از runner داخلی Node استفاده می‌کنند و وابستگی npm ندارند.

## ۳. ابزارها و کتابخانه‌های Android

این بخش فقط برای ساخت اپ Android است. نسخه‌ها و مختصات کامل کتابخانه‌ها در [android/app/build.gradle.kts](android/app/build.gradle.kts) و پلاگین‌های ساخت در [android/build.gradle.kts](android/build.gradle.kts) هستند.

### ابزارهای لازم

| ابزار | نسخهٔ موردنیاز پروژه | لینک رسمی دانلود |
|---|---:|---|
| Android Studio | نسخهٔ سازگار با Android Gradle Plugin 8.13.2 | [دانلود Android Studio](https://developer.android.com/studio) |
| Android SDK Platform | API 36 | [راهنمای نصب SDK و `sdkmanager`](https://developer.android.com/tools/sdkmanager) |
| JDK | 17 | [دانلود Eclipse Temurin JDK 17](https://adoptium.net/temurin/releases/?version=17) |
| Gradle | 8.13 طبق راهنمای فعلی پروژه | [دانلود Gradle 8.13](https://services.gradle.org/distributions/gradle-8.13-bin.zip) |

### وابستگی‌های اصلی اپ

پیوندهای `.aar` یا `.jar` زیر مستقیماً به فایل کتابخانه می‌روند. بسته‌های AndroidX و ML Kit از مخزن رسمی Google Maven می‌آیند؛ OkHttp، Coroutines و JUnit در Maven Central هستند.

| کتابخانه | مختصات و نسخه | فایل |
|---|---|---|
| Compose BOM | `androidx.compose:compose-bom:2026.12.00` | [POM در Google Maven](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |
| Activity Compose | `androidx.activity:activity-compose:1.13.0` | [AAR](https://dl.google.com/dl/android/maven2/androidx/activity/activity-compose/1.13.0/activity-compose-1.13.0.aar) |
| Compose UI | `androidx.compose.ui:ui`؛ نسخه با BOM | [نسخه‌ها در POM مربوط به BOM](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |
| Compose UI Tooling Preview | `androidx.compose.ui:ui-tooling-preview`؛ نسخه با BOM | [نسخه‌ها در POM مربوط به BOM](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |
| Material 3 | `androidx.compose.material3:material3`؛ نسخه با BOM | [نسخه‌ها در POM مربوط به BOM](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |
| Material Icons Extended | `androidx.compose.material:material-icons-extended`؛ نسخه با BOM | [نسخه‌ها در POM مربوط به BOM](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |
| Navigation Compose | `androidx.navigation:navigation-compose:2.10.2` | [AAR](https://dl.google.com/dl/android/maven2/androidx/navigation/navigation-compose/2.10.2/navigation-compose-2.10.2.aar) |
| Lifecycle Runtime KTX | `androidx.lifecycle:lifecycle-runtime-ktx:2.11.1` | [AAR](https://dl.google.com/dl/android/maven2/androidx/lifecycle/lifecycle-runtime-ktx/2.11.1/lifecycle-runtime-ktx-2.11.1.aar) |
| Lifecycle Runtime Compose | `androidx.lifecycle:lifecycle-runtime-compose:2.11.1` | [AAR](https://dl.google.com/dl/android/maven2/androidx/lifecycle/lifecycle-runtime-compose/2.11.1/lifecycle-runtime-compose-2.11.1.aar) |
| Lifecycle ViewModel Compose | `androidx.lifecycle:lifecycle-viewmodel-compose:2.11.1` | [AAR](https://dl.google.com/dl/android/maven2/androidx/lifecycle/lifecycle-viewmodel-compose/2.11.1/lifecycle-viewmodel-compose-2.11.1.aar) |
| Coroutines Android | `org.jetbrains.kotlinx:kotlinx-coroutines-android:1.10.2` | [JAR در Maven Central](https://repo.maven.apache.org/maven2/org/jetbrains/kotlinx/kotlinx-coroutines-android/1.10.2/kotlinx-coroutines-android-1.10.2.jar) |
| OkHttp | `com.squareup.okhttp3:okhttp:4.12.0` | [JAR در Maven Central](https://repo.maven.apache.org/maven2/com/squareup/okhttp3/okhttp/4.12.0/okhttp-4.12.0.jar) |
| DocumentFile | `androidx.documentfile:documentfile:1.0.1` | [AAR](https://dl.google.com/dl/android/maven2/androidx/documentfile/documentfile/1.0.1/documentfile-1.0.1.aar) |
| Camera Camera2 | `androidx.camera:camera-camera2:1.6.2` | [AAR](https://dl.google.com/dl/android/maven2/androidx/camera/camera-camera2/1.6.2/camera-camera2-1.6.2.aar) |
| Camera Lifecycle | `androidx.camera:camera-lifecycle:1.6.2` | [AAR](https://dl.google.com/dl/android/maven2/androidx/camera/camera-lifecycle/1.6.2/camera-lifecycle-1.6.2.aar) |
| Camera View | `androidx.camera:camera-view:1.6.2` | [AAR](https://dl.google.com/dl/android/maven2/androidx/camera/camera-view/1.6.2/camera-view-1.6.2.aar) |
| ML Kit Barcode Scanning | `com.google.mlkit:barcode-scanning:17.3.0` | [AAR](https://dl.google.com/dl/android/maven2/com/google/mlkit/barcode-scanning/17.3.0/barcode-scanning-17.3.0.aar) |
| JUnit | `junit:junit:4.13.2` | [JAR در Maven Central](https://repo.maven.apache.org/maven2/junit/junit/4.13.2/junit-4.13.2.jar) |
| AndroidX Test Runner | `androidx.test:runner:1.7.0` | [AAR](https://dl.google.com/dl/android/maven2/androidx/test/runner/1.7.0/runner-1.7.0.aar) |
| Espresso Core | `androidx.test.espresso:espresso-core:3.7.0` | [AAR](https://dl.google.com/dl/android/maven2/androidx/test/espresso/espresso-core/3.7.0/espresso-core-3.7.0.aar) |
| Compose UI test JUnit4 | `androidx.compose.ui:ui-test-junit4`؛ نسخه با BOM | [نسخه‌ها در POM مربوط به BOM](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |
| Compose UI Tooling | `androidx.compose.ui:ui-tooling`؛ نسخه با BOM | [نسخه‌ها در POM مربوط به BOM](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |
| Compose UI Test Manifest | `androidx.compose.ui:ui-test-manifest`؛ نسخه با BOM | [نسخه‌ها در POM مربوط به BOM](https://dl.google.com/dl/android/maven2/androidx/compose/compose-bom/2026.12.00/compose-bom-2026.12.00.pom) |

### پلاگین‌های ساخت Android

این‌ها خود کتابخانهٔ اپ نیستند، اما برای اجرای Build هم لازم‌اند:

| پلاگین | نسخه | لینک |
|---|---:|---|
| Android Gradle Plugin (`com.android.application`) | 8.13.2 | [فایل POM در Google Maven](https://dl.google.com/dl/android/maven2/com/android/tools/build/gradle/8.13.2/gradle-8.13.2.pom) |
| Kotlin Android (`org.jetbrains.kotlin.android`) | 2.3.21 | [Gradle Plugin Portal](https://plugins.gradle.org/plugin/org.jetbrains.kotlin.android/2.3.21) |
| Kotlin Compose (`org.jetbrains.kotlin.plugin.compose`) | 2.3.21 | [Gradle Plugin Portal](https://plugins.gradle.org/plugin/org.jetbrains.kotlin.plugin.compose/2.3.21) |

Compose UI، Material 3، آیکون‌ها و تست‌های Compose نسخه‌شان را از BOM می‌گیرند؛ فایل BOM به‌تنهایی آن کتابخانه‌ها را نصب نمی‌کند. پلاگین‌های Gradle و وابستگی‌های انتقالی هر کتابخانه هم لازم‌اند. بنابراین فایل‌های بالا به‌تنهایی برای Build آفلاین Android کافی نیستند و کپی‌کردن دستی AAR/JAR به پوشهٔ `libs` جایگزین Gradle نمی‌شود.

برای ساخت آفلاین، پروژه را یک‌بار در Android Studio با اینترنت Sync و Build کنید تا Gradle وابستگی‌های کامل را نگه‌داری کند. سپس Gradle Offline Mode را فعال کنید. در خط فرمان نیز می‌توانید از `--offline` استفاده کنید:

```sh
cd android
gradle --offline :app:assembleDebug
```

حالت آفلاین فقط وقتی کار می‌کند که نسخه‌های دقیق کتابخانه‌ها و پلاگین‌ها از قبل در کش Gradle آن رایانه موجود باشند. مستند Android دربارهٔ [Gradle offline mode](https://developer.android.com/build/profile-your-build) همین محدودیت را توضیح می‌دهد.
