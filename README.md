# Daily Scope — Virtual Office

Daily Scope'un güncel uygulaması Streamlit tabanlı sanal ofistir.

## Uygulama
- Streamlit ana dosyası: `virtual_office/app.py`
- Bağımlılıklar: `virtual_office/requirements.txt`
- Ajan yapılandırması: `virtual_office/data/agents.json`
- Onay kuyruğu: `virtual_office/data/approvals.json`

## Araştırma ajanları
- `virtual_office/scripts/radar.py`: trend ve haber kaynaklarından ürün fırsatı sinyalleri toplar.
- `virtual_office/scripts/search.py`: adayları filtreler ve mağaza arama bağlantıları üretir.
- Zamanlanmış iş akışı: `.github/workflows/virtual-office-scheduler.yml`

## Çalıştırma
Streamlit Community Cloud üzerinde ana dosya olarak `virtual_office/app.py` seçilmelidir.

Yerel çalıştırma:
```bash
pip install -r virtual_office/requirements.txt
streamlit run virtual_office/app.py
```

## Mevcut sınırlar
Araştırma ajanları ürün fırsatı keşfi ve mağaza arama bağlantıları üretir. Ürün fiyatı, satıcı ve stok bilgisi henüz otomatik doğrulanmaz. Instagram'da yayınlama etkin değildir; hiçbir içerik kullanıcı onayı olmadan yayımlanmaz.
