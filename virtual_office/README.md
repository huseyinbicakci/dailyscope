# Daily Scope Virtual Office

Streamlit tabanlı ürün keşfi ve Instagram içerik hazırlama paneli.

## Yerel çalıştırma
```bash
pip install -r virtual_office/requirements.txt
streamlit run virtual_office/app.py
```

## Ajanlar
- Radar: Google Trends Türkiye ve Google News RSS keşif sinyalleri.
- Search: Alışveriş niyeti içeren ürün adaylarını filtreler ve mağaza arama bağlantıları üretir.
- Controller: herkese açık yapılandırılmış ürün verisini kontrol eder; erişim engellerini aşmaz.
- Designer: doğrulanmış ürünler için 1080×1350 PNG/SVG hazırlar.
- Content: doğrulanmış ürün için caption ve hashtag oluşturur.
- Reporting: CSV operasyon raporu üretir.

## Manuel içerik hazırlama
Paneldeki CSV şablonunu indirip zorunlu ürün bilgilerini doldur. CSV'yi yükledikten sonra istersen ürün fotoğrafını da yükleyebilirsin. Panel 1080×1350 PNG ve caption TXT dosyası üretir. Manuel CSV/fotoğraf yüklemeleri Streamlit oturumu kapsamında geçicidir.

## Otomasyon
GitHub Actions iş akışı 6 saatte bir çalışır; ayrıca kod değişikliklerinde ve manuel tetiklemede çalışabilir. Üretilen sonuçları GitHub'a kaydeder. Çakışan eşzamanlı veri güncellemeleri için rebase/yeniden deneme mantığı bulunur.

## Güvenlik ve sınırlar
- robots.txt, HTTP 403/503, CAPTCHA ve erişim kısıtları aşılmaz.
- Otomatik ürün doğrulaması; ürün adı, varyant, satıcı, TRY fiyatı ve stok bilgisinin tamamını gerektirir.
- Ürün fotoğrafı otomatik olarak mağazadan indirilmez; manuel yükleme gerekir.
- Instagram'a otomatik paylaşım yapılmaz. Son kontrol ve paylaşım kullanıcı tarafından Instagram uygulamasında yapılır.
- Streamlit Cloud oturumundaki manuel yüklemeler kalıcı arşiv değildir.
