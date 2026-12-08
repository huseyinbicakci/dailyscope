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
- Manager onayları, Streamlit Community Cloud Secrets içine `GITHUB_TOKEN` eklendiğinde GitHub deposundaki `virtual_office/data/approvals.json` dosyasına kalıcı yazılır. Token için yalnızca bu depoda Contents: Read and write izni ver. Secret tanımlı değilse yerel dosyaya geçici kayıt yapılır.
- Kalıcı onay için Streamlit Community Cloud → App settings → Secrets alanına `GITHUB_TOKEN = "github_pat_..."` ekle. Token'ı sohbetten paylaşma ve herkese açık dosyaya koyma.
- Manuel CSV/fotoğraf yüklemeleri hâlâ oturum kapsamındadır; kalıcı ürün arşivi henüz yapılandırılmamıştır.
- Instagram otomatik paylaşımı kapalıdır. Onay, Instagram'da yayınlama anlamına gelmez.
- 3D ofis etkileşimli görsel arayüzdür; ajanların gerçek çalışma durumu ilgili menü sekmelerinde gösterilir.
- Canlı Streamlit dağıtımının tarayıcı testi ayrıca yapılmalıdır.

## Yerel çalıştırma
```bash
pip install -r virtual_office/requirements.txt
streamlit run virtual_office/app.py
```
