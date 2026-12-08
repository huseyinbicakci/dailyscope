# Daily Scope — Virtual Office

Daily Scope, ürün keşfi ve Instagram paylaşım hazırlığı için Streamlit tabanlı bir araştırma panelidir.

## Uygulama
- Streamlit ana dosyası: `virtual_office/app.py`
- Bağımlılıklar: `virtual_office/requirements.txt`
- Ajan yapılandırması: `virtual_office/data/agents.json`
- Dashboard: https://dailyscope.streamlit.app/

Streamlit Community Cloud ayarında ana dosya olarak `virtual_office/app.py` seçilmelidir.

## Araştırma akışı
1. **Radar** — Google Trends Türkiye ve Google News RSS kaynaklarından keşif sinyalleri toplar. Bu sinyaller satış hacmi veya gerçek talep verisi değildir.
2. **Search** — ürünle ilgili ve alışveriş niyeti taşıyan sinyalleri filtreler; Trendyol, Amazon Türkiye ve Hepsiburada arama bağlantıları üretir.
3. **Controller** — en fazla 4 adayı, aday başına üç ana mağazada (Trendyol, Amazon Türkiye ve Hepsiburada) herkese açık HTML/JSON-LD üzerinden kontrol eder. Ürün adı, varyant, satıcı, TRY fiyatı ve stok bilgisi birlikte bulunmadıkça ürünü doğrulanmış saymaz.
4. **Designer** — yalnızca doğrulanmış ürünler için 1080×1350 SVG taslağı üretir.
5. **Content** — yalnızca doğrulanmış ve stokta görünen ürünler için caption/hashtag taslağı üretir.
6. **Reporting** — kaynak, aday, kontrol ve taslak sayılarını CSV raporuna yazar.

## Zamanlama ve çalıştırma
- GitHub Actions iş akışı: `.github/workflows/virtual-office-scheduler.yml`
- Otomatik çalışma: 6 saatte bir.
- Manuel çalışma: GitHub Actions > **Daily Scope Virtual Office** > **Run workflow**.
- İş akışının kendi veri commit'leri yeni bir çalışmayı tetiklemez; yalnızca zamanlama veya manuel tetikleme çalıştırır.

## Dashboard kullanımı
- Keşif sinyallerini ve mağaza arama bağlantılarını incele.
- Controller bölümünde otomatik kontrolün neden doğrulama yapamadığını gör.
- Manuel doğrulama CSV şablonunu indirip kendi kontrol ettiğin ürün bilgilerini doldurabilirsin. Yüklenen CSV yalnızca o Streamlit oturumunda önizlenir; kalıcı olarak kaydedilmez ve otomatik doğrulama statüsüne dönüştürülmez.
- Hazırlanan SVG görselleri ve caption metinlerini dashboard üzerinden indirebilirsin.

## Güvenlik ve sınırlar
- Her mağaza kontrolünden önce robots.txt kuralları değerlendirilir. 403/503 erişim engelleri aşılmaz; CAPTCHA, oturum açma, proxy veya anti-bot koruması atlatılmaz.
- Arama sayfası bağlantısı ürünün fiyatını veya stokta olduğunu kanıtlamaz.
- Otomatik doğrulama yalnızca herkese açık yapılandırılmış ürün verisi tüm zorunlu alanları sağladığında başarılı sayılır.
- Instagram'a otomatik yayınlama kapalıdır. Sistem kullanıcı onayı olmadan paylaşım yapmaz.
- Şu anki doğrulama denemelerinde bazı mağazalar erişimi engellediği için doğrulanmış ürün/taslak sayısı sıfır olabilir. Bu, fiyat veya stok uydurulmasını önleyen bilinçli bir güvenlik kuralıdır.

## Yerel çalıştırma
```bash
pip install -r virtual_office/requirements.txt
streamlit run virtual_office/app.py
```
