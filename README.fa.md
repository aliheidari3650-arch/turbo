[English](README.md) | [فارسی (Persian)](README.fa.md)

<div dir="rtl">

# توربو — TURBO (`ryoku-speedtest`)

ابزار مدرن، سریع و سبک تست سرعت اینترنت در لینوکس با طراحی **Ryoku Dark**؛ هم به‌صورت **اپلیکیشن دسکتاپ گرافیکی (GTK 4 + libadwaita)** قابل اجرا از منوی برنامه‌ها (`TURBO Speedtest`) و هم به‌شکل **رابط ترمینالی تمام‌صفحه** (`turbo`).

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

### دانلود مستقیم بسته از GitHub Releases (`v1.2.1`)
- **فدورا / RHEL (`.rpm`):** [`turbo-1.2.1-1.noarch.rpm`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.2.1/turbo-1.2.1-1.noarch.rpm)
- **دبیان / اوبونتو (`.deb`):** [`turbo_1.2.1-1_all.deb`](https://github.com/aliheidari3650-arch/turbo/releases/download/v1.2.1/turbo_1.2.1-1_all.deb)

## ویژگی‌ها
- **اپلیکیشن دسکتاپ گرافیکی (`TURBO Speedtest`):** دارای آیکون و میانبر منوی دسکتاپ (`turbo-gui` یا `turbo --gui`) با گیج‌های انیمیشنی سرعت دانلود/آپلود، نمودار زنده خطی و تاریخچه مشترک.
- **رابط ترمینالی بی‌حاشیه و مینیمال (`turbo`):** طراحی هماهنگ با پالت **Ryoku Dark** (`#141212` / `#e6dccb` / `#e2342a`) همراه با امکان تغییر زنده تم به `jade`، `amber` و `ice`.
- **نمودار لحظه‌ای Braille:** رسم زنده منحنی سرعت دانلود و آپلود با دقت نقطه‌ای ۲×۴ یونیکد در ترمینال.
- **پینگ واقعی و سنجش وضعیت استریم/بازی:** اندازه‌گیری دقیق پینگ واقعی شبکه، جیتر، درصد افت بسته، **پینگ زیر بار (Bufferbloat)** و نمره **`A+` تا `F`** همراه با بررسی آماده بودن برای **پخش 4K**، **استریم زنده (Live Stream)**، **گیمینگ** و **تماس تصویری**.
- **محافظت از حریم خصوصی:** آدرس IP عمومی به‌صورت پیش‌فرض مخفی می‌شود تا هنگام اسکرین‌شات امن باشد؛ با کلید **`[i]`** یا دکمه `IP: Mask` قابل تغییر است.

## دستورات و گزینه‌ها

</div>

```bash
turbo-gui                             # اجرای اپلیکیشن گرافیکی دسکتاپ (یا از منوی برنامه‌ها)
turbo --gui                           # باز کردن محیط گرافیکی از ترمینال
turbo                                 # اجرای رابط تعاملی تمام‌صفحه TURBO در ترمینال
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

## کلیدهای میانبر در محیط ترمینال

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
