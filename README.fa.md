[English](README.md) | [فارسی (Persian)](README.fa.md)

<div dir="rtl">

# توربو — TURBO (`ryoku-speedtest`)

ابزار مدرن، سریع و بدون وابستگی تست سرعت اینترنت در ترمینال لینوکس با طراحی مینیمال **Ryoku Dark**، بهینه‌شده برای **Ghostty** و هر ترمینال با پشتیبانی از رنگ ۲۴-بیتی (TrueColor).

</div>

![TURBO Terminal Speedtest](assets/turbo-preview.png)

<div dir="rtl">

## نصب سریع از ترمینال

### فدورا / RHEL / openSUSE (`dnf`)

</div>

```bash
sudo dnf config-manager addrepo --from-repofile=https://aliheidari3650-arch.github.io/turbo/rpm/turbo.repo
sudo dnf install turbo
```

<div dir="rtl">

### دبیان / اوبونتو / لینوکس مینت (`apt`)

</div>

```bash
echo "deb [trusted=yes] https://aliheidari3650-arch.github.io/turbo/deb ./" | sudo tee /etc/apt/sources.list.d/turbo.list
sudo apt update && sudo apt install turbo
```

<div dir="rtl">

### نصب تک‌خطی همگانی

</div>

```bash
curl -fsSL https://raw.githubusercontent.com/aliheidari3650-arch/turbo/main/install.sh | sudo bash
```

<div dir="rtl">

### دانلود مستقیم بسته از GitHub Releases
- **فدورا / RHEL (`.rpm`):** [`turbo-1.0.0-1.noarch.rpm`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.0.0/turbo-1.0.0-1.noarch.rpm)
- **دبیان / اوبونتو (`.deb`):** [`turbo_1.0.0-1_all.deb`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.0.0/turbo_1.0.0-1_all.deb)

## ویژگی‌ها
- **رابط ترمینالی بی‌حاشیه و مینیمال:** طراحی هماهنگ با پالت **Ryoku Dark** (`#141212` / `#e6dccb` / `#e2342a`) همراه با امکان تغییر زنده تم به `jade`، `amber` و `ice`.
- **نمودار لحظه‌ای Braille:** رسم زنده منحنی سرعت دانلود و آپلود با دقت نقطه‌ای ۲×۴ یونیکد.
- **پینگ واقعی و سنجش وضعیت استریم/بازی:** اندازه‌گیری دقیق پینگ واقعی شبکه، جیتر، درصد افت بسته، **پینگ زیر بار (Bufferbloat)** و نمره **`A+` تا `F`** همراه با بررسی آماده بودن برای **پخش 4K**، **استریم زنده (Live Stream)**، **گیمینگ** و **تماس تصویری**.
- **پشتیبانی از چند ارائه‌دهنده:** استفاده پیش‌فرض از **Cloudflare Speed Test** (بدون نیاز به کلید API) و پشتیبانی از سرور شخصی یا **LibreSpeed** (`--server-url`).
- **محافظت از حریم خصوصی:** آدرس IP عمومی به‌صورت پیش‌فرض مخفی می‌شود تا هنگام اسکرین‌شات امن باشد؛ با کلید **`[i]`** یا فلگ `--show-ip` قابل تغییر است.
- **بدون وابستگی خارجی:** نوشته شده با کتابخانه استاندارد Python 3 (`>= 3.10`).

## دستورات و گزینه‌ها

</div>

```bash
turbo                                 # اجرای رابط تعاملی تمام‌صفحه TURBO
turbo --simple                        # نمایش خلاصه و سریع به سبک Ryoku
turbo --json                          # خروجی JSON برای اسکریپت‌ها
turbo --history                       # نمایش جدول تاریخچه آزمایش‌های قبلی
turbo --mode quick                    # تست سریع ۴ ثانیه‌ای (یا standard / full)
turbo --single                        # تست تک‌جریانی (Single-stream)
turbo --theme jade                    # تغییر تم: ryoku | jade | amber | ice
turbo --show-ip                       # نمایش کامل آدرس IP
turbo --export report.md              # ذخیره گزارش با فرمت JSON یا Markdown
```

<div dir="rtl">

## کلیدهای میانبر در محیط تعاملی

| کلید | عملکرد |
| --- | --- |
| `r` | اجرای مجدد تست |
| `m` | تغییر حالت تست (`quick` ← `standard` ← `full`) |
| `h` | باز و بسته کردن پنجره تاریخچه |
| `e` | خروجی گرفتن از گزارش در پوشه خانگی |
| `i` | نمایش یا مخفی کردن آدرس IP |
| `t` | تغییر زنده تم رنگی |
| `q` | خروج تمیز |

## مجوز انتشار
این پروژه تحت مجوز **[MIT License](LICENSE)** منتشر شده است.

</div>
