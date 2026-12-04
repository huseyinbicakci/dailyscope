# Daily Scope — Commerce Office MVP

## Yeni çalışma dalı
`commerce-office-mvp`

Bu dal, mevcut haber merkezini koruyarak ticaret/ürün araştırma ofisinin ilk prototipini ekler.

## Çalıştırma
```bash
pip install -r requirements.txt
streamlit run office_app.py
```

## İlk sürümde çalışan parçalar
- AI ofis panosu ve görev rolleri
- Ürün URL'si üzerinden herkese açık Schema.org / JSON-LD ürün metaverisi okuma denemesi
- Bulunan ürünleri oturum içinde listeleme
- Ürün karşılaştırma tablosu
- Instagram açıklama taslağı
- İnsan onayı uyarısı ve görev günlüğü
- Moda ve kozmetik marka havuzu

## Bilinçli sınırlar
- Bu sürüm otonom ajan veya zamanlanmış crawler değildir.
- Her mağazanın ürün sayfası JSON-LD sunmaz; bazıları erişimi engelleyebilir.
- Fiyat/indirim geçmişi henüz tutulmaz; gösterilen fiyat, yalnızca kontrol anındaki sayfa verisidir.
- Ürün fotoğraflarını kopyalama veya yeniden yayınlama izni varsayılmaz.
- Affiliate bağlantısı üretimi ve Instagram API ile otomatik yayınlama etkin değildir.
- Araştırma sonuçları bu ilk sürümde Streamlit oturumunda tutulur; kalıcı Supabase ürün tabloları sonraki aşamada tasarlanacaktır.
- URL fetch yalnızca HTTPS bağlantılarını kabul eder; yine de bunu üretim ortamına açmadan önce daha kapsamlı SSRF ve alan adı izin listesi kontrolleri eklenmelidir.

## Sonraki geliştirme adımları
1. Supabase ürün, fiyat gözlemi, görev ve editoryal onay tabloları.
2. Kaynak başına izin/erişim adaptörleri ve ürün sayfası doğrulaması.
3. Fiyat geçmişi, satıcı ve varyant eşleştirme.
4. İçerik görsel üretim hattı ve telif/marka kontrolleri.
5. Affiliate bağlantı yönetimi.
6. Zamanlanmış görevler, ajan durumları ve bildirimler.
7. İsteğe bağlı Instagram yayın entegrasyonu; yalnızca kullanıcı onayıyla.
