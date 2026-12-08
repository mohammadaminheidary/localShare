# Windows 7 x64 — نصب LocalShare به‌صورت آفلاین

این مجموعه برای **Windows 7 SP1 x64 + CPython 3.8.10 x64** تهیه شده است. Python 3.8 آخرین نسخه‌ای است که Python برای Windows 7 توصیه می‌کند. فایل‌های داخل این پوشه فقط برای Windows x64 و ABI مربوط به CPython 3.8 هستند.

## پیش‌نیاز ویندوز

Windows 7 باید Service Pack 1 و به‌روزرسانی [KB2533623](https://support.microsoft.com/help/2533623) را داشته باشد. اگر Python هنگام نصب خطای نیازمندی سیستم نشان داد، این به‌روزرسانی را نصب و Windows را دوباره راه‌اندازی کنید.

## نصب روی کامپیوتری که اینترنت ندارد

کل پوشهٔ پروژه را منتقل کنید؛ فایل نصاب Python و تمام wheelهای این پوشه باید حفظ شوند. بهتر است پروژه در مسیری کوتاه مانند `C:\LocalShare` باشد تا محدودیت طول مسیر Windows 7 ایجاد مشکل نکند. از File Explorer فایل `install_windows.bat` را اجرا کنید. این کار Python 3.8.10 را در صورت نیاز نصب می‌کند، `.venv` می‌سازد و بسته‌ها را از همین پوشه به‌صورت آفلاین نصب می‌کند.

بعد از نصب، در پنجرهٔ Command Prompt و پوشهٔ پروژه اجرا کنید:

```bat
.venv\Scripts\python.exe run.py
```

برای نصب ابزارهای تست هم به‌جای اجرای عادی، `install_windows.bat --dev` را اجرا کنید و سپس:

```bat
.venv\Scripts\python.exe -m pytest
```

اگر `.venv` از نسخهٔ دیگری از Python ساخته شده، نام پوشه را به `.venv-old` تغییر دهید؛ نصب‌کننده آن را حذف یا جایگزین نمی‌کند. نصب Python 3.8.10 هم فقط برای حساب کاربری فعلی Windows است.

## فایل‌ها و کنترل یکپارچگی

- `../python-3.8.10-amd64.exe`: نصب‌کنندهٔ رسمی ۶۴ بیتی از python.org.
- `SHA256SUMS.txt`: SHA-256 همهٔ wheelهای این پوشه.
- `../SHA256SUMS-WINDOWS7.txt`: SHA-256 نصب‌کنندهٔ Python.
- `../../backend/requirements-windows7.txt`: مجموعهٔ نسخه‌های ثابت اجرای سرور.
- `../../backend/requirements-windows7-dev.txt`: نسخهٔ دارای pytest و httpx برای توسعه.

نصاب قبل از اجرای فایل Python، SHA-256 آن را بررسی می‌کند. برای بررسی Wheelها با `certutil`:

```bat
for %F in (*.whl) do @certutil -hashfile "%F" SHA256
```

این Wheelها را روی macOS، Windows 32-bit، Windows ARM64 یا Python 3.13 نصب نکنید.

## محدودیت پشتیبانی

Python 3.8 در 7 اکتبر 2024 به پایان پشتیبانی رسیده و Windows 7 نیز دیگر به‌روزرسانی امنیتی عمومی دریافت نمی‌کند. این setup برای سازگاری با سیستم قدیمی آماده شده است؛ روی کامپیوتر متصل به اینترنت عمومی استفاده نشود. برنامه روی دستگاه واقعی Windows 7 در این مرحله اجرا و سخت‌افزاری اعتبارسنجی نشده است.
