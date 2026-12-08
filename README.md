# Daily Scope — Virtual Office

Daily Scope, Türkiye odaklı ürün keşfi ve Instagram paylaşım taslağı hazırlamak için Streamlit tabanlı bir araştırma panelidir.

## Uygulama
- Panel: https://dailyscope.streamlit.app/
- Streamlit ana dosyası: `virtual_office/app.py`
- Ajanlar ve veriler: `virtual_office/data/`
- Zamanlanmış iş akışı: `.github/workflows/virtual-office-scheduler.yml` (6 saatte bir)

## İş akışı
1. **Radar:** Google Trends Türkiye ve Google News RSS üzerinden keşif sinyalleri toplar. Bunlar satış sıralaması veya satın alma verisi değildir.
2. **Search:** Ürün adı içeren sinyallerde açık satın alma/fiyat/inceleme niyeti arar ve Trendyol, Amazon Türkiye, Hepsiburada arama bağlantıları üretir.
3. **Controller:** En fazla 4 adayı üç mağazanın herkese açık yapılandırılmış ürün verisinden kontrol eder. Ürün adı, varyant, satıcı, TRY fiyatı ve stok bilgisi birlikte doğrulanmadan ürün onaylanmaz.
4. **Designer / Content:** Doğrulanan ürün için 1080×1350 PNG/SVG ve açıklama/hashtag taslağı üretir. Ürün fotoğrafı bu otomatik akışta alınmaz.
5. **Manuel doğrulama:** Panelde CSV şablonu indirilebilir. Kullanıcı mağazada kontrol ettiği ürün bilgilerini CSV ile yükleyebilir; ürün fotoğrafını ayrıca yükleyerek 4:5 görsel oluşturabilir.
6. **Reporting:** Araştırma ve doğrulama sonuçlarını CSV raporuna aktarır.

## Panel kullanımı
- Radar ve Search bölümlerinden keşifleri incele.
- Controller bölümünde mağaza erişim durumlarını ve manuel kontrol bağlantılarını gör.
- Manuel doğrulama CSV şablonunu indir; ürün adı, varyant, satıcı, fiyat, stok ve kontrol zamanını doldur.
- Doldurulmuş CSV'yi yükle. İstersen her ürün için ürün fotoğrafı da ekle.
- Görseli PNG, açıklamayı TXT olarak indir. Yüklenen CSV ve fotoğraflar mevcut Streamlit oturumu içindir; kalıcı arşiv garantisi yoktur.

## Bilinen sınırlar
- Son doğrulama denemesinde Trendyol robots.txt erişimi engelledi, Hepsiburada robots.txt 403 döndürdü, Amazon Türkiye'de 503 ve boş yapılandırılmış sonuçlar görüldü. Bu engeller aşılmaz.
- Mağaza arama bağlantısı fiyat veya stok kanıtı değildir. Otomatik doğrulama ancak tüm zorunlu bilgiler yapılandırılmış veride bulunduğunda başarılı olur.
- Haber başlıkları ürün satış verisi değildir. Arama filtresi zayıf/editoryal adayları azaltmak için satın alma niyeti şartını sıkılaştırır.
- Instagram otomatik yayınlama kapalıdır. Kullanıcı içeriği indirip kendi hesabında manuel paylaşır.
- GitHub Actions araştırmayı 6 saatte bir çalıştırır; kesintisiz tarayıcı veya sürekli açık ajan değildir.
- Streamlit panelinin canlı ortam testi ayrıca yapılmalıdır.
