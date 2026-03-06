# YAPI SEKTOR ERP DESKTOP APP

Şantiye ve çalışan bazlı **yevmiye**, **ödeme** ve **iş kalemi** yönetimini tek bir masaüstü uygulamasında birleştiren, inşaat firmalarının saha–ofis operasyonlarını düzenli ve izlenebilir hale getirmeyi amaçlayan ERP uygulaması.

- **Hedef kullanıcı**: İnşaat firması yönetiminden sorumlu çalışanlar (şantiye şefliği, muhasebe/finans, proje yönetimi)
- **Teknolojiler**: Python, Qt (PySide6), SQLite, pandas, XlsxWriter (Excel export)
- **Platform**: Linux (gerekli build alınması durumunda diğer platformlar)

---

## Özellikler

- **Şantiye bazlı kayıt ve takip**
- **Çalışan bazlı yevmiye yönetimi**
- **Ödeme/avans takibi** (tarih, tutar, açıklama vb.)
- **İş kalemi yönetimi** (iş kırılımı, kayıtların raporlanması)
- **SQLite veritabanı ile yerel, hızlı çalışma**
- **Excel dışa aktarım**
  - pandas ile rapor/veri işleme
  - XlsxWriter ile `.xlsx` üretimi
- **Qt (PySide6) ile masaüstü arayüz**
- **Yedekleme altyapısı** (veritabanı yedekleri)

---

## Kurulum

### Gereksinimler

- Python **3.10+**
- Linux ortamı (geliştirme/çalıştırma)
- `pip` / `venv`

### Depoyu klonlayın

```bash
git clone <REPO_URL>
cd <REPO_FOLDER>
```

### Sanal ortam (venv) oluşturun ve bağımlılıkları kurun

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Uygulamayı çalıştırma

```bash
python main_qt.py
```

Alternatif giriş dosyası:

```bash
python main.py
```

---

## Kullanım

1. Uygulamayı çalıştırın (`main_qt.py`).
2. Şantiye/çalışan kayıtlarınızı oluşturun veya mevcut kayıtları yönetin.
3. Yevmiye ve ödeme girişlerini şantiye/çalışan bazında işleyin.
4. Raporlama ekranlarından filtreleyin ve sonuçları **Excel** olarak dışa aktarın.
5. İhtiyaç halinde veritabanı yedeği alın.

### Veritabanı (SQLite)

Uygulama verileri SQLite üzerinde saklanır. Örnek veritabanı dosyası:

- `yevmiye.db`

---

## Proje Yapısı

```text
.
├── app/
│   ├── qt/                      # PySide6 UI (pencereler, dialoglar, görünüm/tema)
│   ├── repositories/            # Veri erişim katmanı (SQLite sorguları, CRUD)
│   ├── services/                # İş kuralları ve uygulama servisleri
│   ├── connection_manager.py    # DB bağlantı yönetimi
│   ├── context.py               # Uygulama bağlamı / ortak bağımlılıklar
│   └── db.py                    # DB yardımcıları / kurulum / erişim noktaları
├── tests/                       # Testler
├── YedekVeritabanı/             # Veritabanı yedekleri
├── requirements.txt             # Python bağımlılıkları
├── main.py                      # Alternatif giriş noktası
├── main_qt.py                   # Qt uygulaması giriş noktası
└── Update.txt                   # Proje güncelleme notları
```

---

## Katkıda Bulunma

Bu proje kapalı kullanıma yönelik olarak paylaşıldığı için dış katkı (PR) kabul edilmemektedir.

- Hata/öneri notlarınızı **Issue** olarak paylaşabilirsiniz.

---

## Lisans

Bu proje **lisanslanmamıştır** (**All Rights Reserved**).

- Kodun kopyalanması, dağıtılması, değiştirilmesi, yeniden yayımlanması veya ticari/üretim amaçlı kullanımı **izinsiz yasaktır**.
- Proje **yalnızca portföyde sergileme amacıyla** paylaşılmaktadır.
