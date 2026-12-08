# Daily Scope — Virtual Office

Türkiye odaklı ürün keşfi, doğrulama ve Instagram içerik hazırlığı için Streamlit tabanlı sanal ofis.

## Panel
- Canlı adres: https://dailyscope.streamlit.app/
- Streamlit ana dosyası: `virtual_office/app.py`
- Her ajan için ayrı menü: Ofis, Radar, Search, Controller, Designer, Content, Manager, Reporting.
- 3D açık ofis: sürükleyerek döndürme, tekerlekle yakınlaştırma ve masa seçimi.
- Streamlit Community Cloud ayarında ana dosya `virtual_office/app.py` olmalıdır.

## Ajan akışı
1. Radar: Google Trends Türkiye ve Google News RSS keşif sinyalleri.
2. Search: alışveriş niyeti bulunan somut ürün adaylarını filtreler ve mağaza arama bağlantıları üretir.
3. Controller: herkese açık ürün yapılandırılmış verisini kontrol eder; ürün adı, varyant, satıcı, TRY fiyatı ve stok bilgisi birlikte bulunmadan doğrulamaz.
4. Designer: doğrulanmış ürünler için 1080×1350 PNG/SVG taslağı üretir.
5. Content: caption ve hashtag taslağı üretir.
6. Manager: taslakları onaylama/reddetme ekranı sağlar.
7. Reporting: CSV operasyon raporu üretir.

## Manuel doğrulama
Controller menüsünden CSV şablonunu indir, ürün sayfasında kontrol ettiğin alanları doldur ve tekrar yükle. Ürün fotoğrafını da ekleyerek 4:5 PNG oluşturabilirsin. Bu manuel dosyalar Streamlit oturumu içinde işlenir; kalıcı ürün arşivi değildir.

## Zamanlama
GitHub Actions iş akışı `.github/workflows/virtual-office-scheduler.yml` 6 saatte bir çalışır; ayrıca kod değişikliklerinde ve manuel tetiklemede çalışabilir.

## Sınırlar ve açık işler
- Trendyol robots.txt, Hepsiburada 403 ve Amazon Türkiye 503 gibi erişim engelleri aşılmaz. Otomatik doğrulama bu nedenle sıfır ürün döndürebilir.
- Mağaza arama bağlantısı fiyat veya stok kanıtı değildir.
- Ürün fotoğrafı mağazalardan otomatik çekilmez; manuel yükleme gerekir.
- Manager onayları şu an uygulamanın yerel dosyasına yazılır. Streamlit yeniden başlatma/yeniden dağıtımında kalıcılık garantisi yoktur. Kalıcı onay ve ürün arşivi için kalıcı veritabanı veya güvenli GitHub entegrasyonu yapılandırılmalıdır.
- Instagram otomatik paylaşımı kapalıdır. Onay, Instagram'da yayınlama anlamına gelmez.
- 3D ofis etkileşimli görsel arayüzdür; ajanların gerçek çalışma durumu ilgili menü sekmelerinde gösterilir.
- Canlı Streamlit dağıtımının tarayıcı testi ayrıca yapılmalıdır.

## Yerel çalıştırma
```bash
pip install -r virtual_office/requirements.txt
streamlit run virtual_office/app.py
```
