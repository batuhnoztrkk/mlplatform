# MLPlatform — Dataset Yönetimi, Tek Tıkla Eğitim, Değerlendirme ve İnsan-Üzerinde (Anket) Doğrulama


## 📌 Ödev Teslim Bilgileri

| Alan                             | Bilgi                                                                                    |
| -------------------------------- | ---------------------------------------------------------------------------------------- |
| **Ders Adı**                     | İleri Makine Öğrenimi                                                                    |
| **Dönem**                        | 2025–2026                                                                                |
| **Ödev Adı**                     | Üniversite Öğrencilerinde Ruh Sağlığı ve Depresyonun Tahmini İçin Web Tabanlı Bir Makine Öğrenimi Platformunun Geliştirilmesi ve Uygulanması / MLPlatform: Uçtan Uca ML Deney Platformu (Dataset → İşleme → Eğitim → Metrikler → Anket) |
| **Danışman / Öğretim Üyesi**     | **Dr. Öğr. Üyesi Pınar Özen**                                                                         |
| **Öğrenci Adı Soyadı**           | **Batuhan Öztürk** ([GitHub][2])                                                         |
| **Okul No**                      | **202585151028** ([GitHub][2])                                                           |
| **Bölüm / Fakülte / Üniversite** | **Bilgisayar Mühendisliği / Lisansüstü Eğitim Enstitüsü / Kütahya Dumlupınar Üniversitesi**                                                                         |
| **Teslim Tarihi**                | **06.01.2026**                                                                         |
| **Repo**                         | `batuhnoztrkk/mlplatform` ([GitHub][1])                                                  |

---

## İçindekiler

* [Projenin Temel Amacı](#projenin-temel-amacı)
* [Öne Çıkan Özellikler](#öne-çıkan-özellikler)
* [Mimari Genel Bakış](#mimari-genel-bakış)
* [Klasör Yapısı](#klasör-yapısı)
* [Kullanılan Teknolojiler](#kullanılan-teknolojiler)
* [Kurulum ve Çalıştırma (Docker)](#kurulum-ve-çalıştırma-docker)
* [Ortam Değişkenleri (.env)](#ortam-değişkenleri-env)
* [İlk Çalıştırma Akışı](#ilk-çalıştırma-akışı)
* [Platform Kullanımı (Uçtan Uca Senaryolar)](#platform-kullanımı-uçtan-uca-senaryolar)
* [Model Eğitim ve Değerlendirme Mantığı](#model-eğitim-ve-değerlendirme-mantığı)
* [Anket (Human Evaluation) Modülü](#anket-human-evaluation-modülü)
* [Realtime (Canlı Log/İlerleme) Mantığı](#realtime-canlı-logilerleme-mantığı)
* [Sık Karşılaşılan Sorunlar](#sık-karşılaşılan-sorunlar)
* [Geliştirme Notları ve Yol Haritası](#geliştirme-notları-ve-yol-haritası)

---

## Projenin Temel Amacı

MLPlatform’un temel hedefi; **bir veri setini sisteme yükleyip**, bu veri seti üzerinde **ön işleme / dönüştürme / özellik mühendisliği** adımlarını yönetmek, sistemde tanımlı **algoritmalar + tüm hiperparametreleri** üzerinden **tek tıkla eğitim** başlatmak ve ortaya çıkan modeli hem **eğitim** hem de **test verisi** üzerinde **performans metrikleri** ile değerlendirmektir.

Buna ek olarak platform; istenen **model + veri seti** kombinasyonu için **anket (human evaluation)** oluşturup, gerçek kullanıcıların/katılımcıların verdiği yanıtlarla modelin **insan-üzerindeki pratik başarımını** ölçmeyi hedefler. Bu yaklaşım; klasik metriklerin (accuracy/F1/MAE vb.) yanında “gerçek kullanıcı algısı / doğrulama” katmanını sisteme entegre eder.

Özetle:
**Dataset** → **İşleme** → **Algoritma + Hiperparametre Seçimi** → **Eğitim** → **Test/Metrikler** → **Anket/İnsan Doğrulaması** → **Raporlama & Dashboard**

---

## Öne Çıkan Özellikler

### 1) Dataset Yönetimi

* Dataset yükleme (CSV/Excel vb. — projedeki uygulamaya göre)
* Veri doğrulama (kolon tipleri, eksik değerler, hedef değişken kontrolü)
* Train/Test (ve opsiyonel Validation) ayrımı
* Dataset sürümleme mantığı (aynı datasetin farklı “işlenmiş” kopyaları)
* Özet istatistikler / veri profili (min-max, ortalama, eksik oranları, sınıf dağılımı vb.)

### 2) Proje Bazlı Organizasyon

* “Project” kavramı ile dataset + deneylerin gruplanması
* Aynı veri seti üzerinde farklı algoritmaların karşılaştırılması
* Deney geçmişi ve tekrar üretilebilirlik (reproducibility) için kayıt mantığı

### 3) Tek Tıkla Model Eğitimi

* Sistem içinde tanımlı algoritmalar (klasik ML / gerekirse DL)
* Hiperparametrelerin:

  * manuel girilmesi (UI üzerinden)
  * veya preset/şablonlar üzerinden seçilmesi
  * veya grid/random search gibi otomatik tarama (varsa)
* Eğitim sürecinin loglanması ve sonuçların kaydı

### 4) Performans Metrikleri ve Raporlama

* Eğitim ve test skorları
* Sınıflandırma için: Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix, PR Curve
* Regresyon için: MAE, MSE, RMSE, R², MAPE
* Opsiyonel: Cross-validation skorları, learning curve, feature importance / SHAP benzeri açıklanabilirlik

### 5) Anket (Human Evaluation)

* Modelin çıktılarının (tahmin/prediction) kullanıcıya gösterimi
* Katılımcı geri bildirimi toplama (doğru/yanlış, memnuniyet, güven, yorum)
* İnsan geri bildirimi ile model performansının ölçülmesi:

  * “insan onayı oranı”
  * “kullanıcı güven skoru”
  * “öznitelik bazlı problem alanları” analizi

### 6) Realtime / Canlı İzleme

* Eğitim sırasında canlı log akışı
* İlerleme göstergesi (progress bar)
* Uzun süren işleri arka planda yürütme (job queue) + UI’da durum güncelleme

---

## Mimari Genel Bakış

Repo yapısı; çok büyük olasılıkla **Django tabanlı** bir web uygulaması mimarisi (server-rendered template + dashboard) ve arka planda asenkron işler için **Celery** (ve schedule/beat) yaklaşımını takip eder. Bunu; repoda bulunan `manage.py` (Django), `celerybeat-schedule` (Celery Beat), `nginx/conf.d` (reverse proxy), `templates` ve `staticfiles` klasörleri işaret eder. ([GitHub][1])

### Yüksek seviye bileşenler (mantıksal)

* **Web Uygulaması (Django)**: UI, API endpoint’leri, auth, dashboard
* **Worker (Celery)**: eğitim, metrik hesaplama, veri işleme gibi uzun işler
* **Scheduler (Celery Beat)**: periyodik görevler (temizlik, tekrar eğitim, rapor üretimi vb.)
* **DB (muhtemelen PostgreSQL)**: kullanıcılar, dataset metadata, deneyler, sonuçlar, anket yanıtları
* **Cache/Broker (muhtemelen Redis)**: Celery broker + websocket/pubsub + cache
* **Nginx**: statik dosyalar + reverse proxy

### Örnek konteyner diyagramı (Docker Compose varsayımı)

```mermaid
flowchart LR
  U[User / Browser] --> N[Nginx]
  N --> W[Web: Django (Gunicorn/ASGI)]
  W --> DB[(PostgreSQL)]
  W --> R[(Redis)]
  W <--> RT[Realtime (WebSocket/ASGI)]
  W --> C[Celery Worker]
  B[Celery Beat] --> C
  C --> DB
  C --> R
```

---

## Klasör Yapısı

Repo kök dizininde görünen ana modüller: ([GitHub][1])

* `accounts/` → Kullanıcı, kimlik doğrulama, yetkilendirme, profil vb.
* `core/` → Ortak yardımcılar, base modeller, utils, ortak ayarlar/servisler
* `dashboard/` → Yönetim paneli / metrik ekranları / rapor görünümleri
* `datasets/` → Dataset yükleme, saklama, işleme, versiyonlama
* `ml_experiments/` → Deney (experiment) yönetimi: eğitim işleri, hiperparametre, metrik hesaplama
* `mlplatform/` → Projenin ana Django projesi (settings/urls/asgi-wsgi vb.)
* `nginx/conf.d/` → Nginx site konfigürasyonu
* `polls/` → Anket sistemi (human evaluation), soru/yanıt modelleri
* `projects/` → Proje tanımı: datasetleri ve deneyleri gruplayan üst seviye yapı
* `realtime/` → Canlı güncellemeler (websocket / event-stream / durum bildirimi)
* `scripts/` → Kurulum/seed/otomasyon scriptleri
* `staticfiles/core/` → Toplanmış statik dosyalar (collectstatic çıktısı gibi)
* `templates/` → HTML template’ler (server-side render)
* `.env.example` → Örnek environment değişkenleri
* `Dockerfile` → Docker image üretimi
* `docker-compose.yml` → Çoklu servis orkestrasyonu
* `makefile` → Kısayol komutlar
* `requirements.txt` → Python bağımlılıkları
* `celerybeat-schedule` → Celery beat runtime schedule dosyası (genelde volume ile kalıcı tutulur)

---

## Kullanılan Teknolojiler

> Aşağıdaki liste; repo yapısı ve dosya isimlerinden **doğrulanabilen** parçalar + **muhtemel** bileşenler olarak ikiye ayrılmıştır.

### Repo yapısından doğrulanabilenler

* **Python** (repo dili ağırlıklı Python) ([GitHub][1])
* **Django** (`manage.py` varlığı) ([GitHub][1])
* **HTML/CSS/JS** (template + statik dosyalar; repo dil dağılımında HTML/CSS/JS var) ([GitHub][1])
* **Docker** (`Dockerfile`, `docker-compose.yml`) ([GitHub][1])
* **Nginx** (`nginx/conf.d`) ([GitHub][1])
* **Celery (muhtemel)** (`celerybeat-schedule` varlığı Celery Beat kullanımına işaret eder) ([GitHub][1])
* **Make** (`makefile`) ([GitHub][1])

### Tipik bir ML platformu olarak (konfigürasyona göre değişebilir)

> **Uyarı:** Aşağıdakiler “makine öğrenimi platformu” gereksinimleri ve klasör adlarının (ml_experiments, realtime, polls) işaret ettiği desenler nedeniyle **yüksek olasılıklı** bileşenlerdir; net doğrulama için `requirements.txt` ve uygulama kodu içeriğine bakınız.

* **Veri bilimi**: `numpy`, `pandas`
* **ML**: `scikit-learn` (klasik algoritmalar ve metrikler)
* **Görselleştirme/Rapor**: `matplotlib`, `plotly` veya benzeri
* **Veritabanı**: PostgreSQL (Docker Compose ile sık kullanım)
* **Mesaj kuyruğu/cache**: Redis (Celery broker + realtime)
* **ASGI/WebSocket**: Django Channels veya benzeri bir realtime altyapı
* **Model kaydı/serileştirme**: `joblib`, `pickle` (dikkatli kullanım)
* **Arka plan işler**: Celery worker + Celery beat

---

## Kurulum ve Çalıştırma (Docker)

### Ön Koşullar

* Docker Engine (güncel)
* Docker Compose (plugin)
* (Opsiyonel ama önerilir) GNU Make

### 1) Repoyu klonlayın

```bash
git clone https://github.com/batuhnoztrkk/mlplatform.git
cd mlplatform
```

### 2) Environment dosyasını oluşturun

Repo kökünde `.env.example` bulunduğu için genellikle şu akış izlenir: ([GitHub][1])

```bash
cp .env.example .env
```

Ardından `.env` içindeki değerleri kendi makinenize göre düzenleyin (aşağıdaki [Ortam Değişkenleri](#ortam-değişkenleri-env) bölümüne bakın).

### 3) Docker ile ayağa kaldırın

Docker Compose için tipik komut:

```bash
docker compose up --build
```

Eğer makefile içinde kısayollar tanımlandıysa (ör. `make up`, `make build`, `make logs`), bunlar tercih edilebilir. ([GitHub][1])

### 4) Migration + static (ilk sefer)

Django projelerinde ilk çalıştırmada genellikle:

```bash
docker compose exec web python manage.py migrate
docker compose exec web python manage.py collectstatic --noinput
docker compose exec web python manage.py createsuperuser
```

---

## Ortam Değişkenleri (.env)

`.env.example` bulunduğu için proje muhtemelen environment tabanlı konfigürasyonla çalışır. ([GitHub][1])
Aşağıdaki liste **standart Django + Docker + Celery** kurulumlarında sık görülen değişkenlerdir. Sizdeki `.env.example` ile birebir eşleşmeyebilir; **esas kaynak `.env.example` dosyanızdır**.

### Django (Web)

* `DJANGO_SECRET_KEY` → Güvenlik anahtarı
* `DJANGO_DEBUG` → `0/1` veya `true/false`
* `DJANGO_ALLOWED_HOSTS` → domain/host listesi
* `DJANGO_SETTINGS_MODULE` → (örn. `mlplatform.settings`)
* `CSRF_TRUSTED_ORIGINS` → reverse proxy arkasında önemli olabilir

### Veritabanı

* `POSTGRES_DB`
* `POSTGRES_USER`
* `POSTGRES_PASSWORD`
* `POSTGRES_HOST`
* `POSTGRES_PORT`

Alternatif olarak tek satır:

* `DATABASE_URL=postgres://user:pass@host:5432/dbname`

### Celery / Broker

* `CELERY_BROKER_URL` (örn. `redis://redis:6379/0`)
* `CELERY_RESULT_BACKEND` (örn. `redis://redis:6379/1`)

### Realtime / Websocket (varsa)

* `REDIS_URL` (pubsub/cache)
* `ASGI` ile ilgili ayarlar (örn. `DJANGO_ASGI_APPLICATION` — settings içinden gelir)

### Dosya/Medya

* `MEDIA_ROOT`, `MEDIA_URL`
* (Eğer S3/MinIO varsa) `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_STORAGE_BUCKET_NAME` vb.

---

## İlk Çalıştırma Akışı

Aşağıdaki akış; Docker ile “ilk kez” çalıştırmada pratik bir check-list olarak düşünülmelidir:

1. `.env` oluştur
2. `docker compose up --build`
3. `migrate`
4. `collectstatic`
5. admin kullanıcı oluştur (`createsuperuser`)
6. tarayıcıdan uygulamayı aç
7. dataset yükle → proje oluştur → deney başlat → metrikleri gör → anket oluştur

---

## Platform Kullanımı (Uçtan Uca Senaryolar)

Aşağıdaki bölümler; platformun hedeflediği iş akışını “ödev senaryosu” şeklinde uçtan uca anlatır.

### Senaryo A — Dataset yükle → İşle → Eğitim → Test metrikleri

1. **Dataset yükleme (datasets modülü)**

* UI’da “Datasets” alanından dosya yüklenir.
* Sistem, dosyayı kaydeder ve dataset metadata üretir:

  * satır sayısı, kolon sayısı
  * veri tipleri (sayısal/kategorik)
  * hedef kolon (label/target) seçimi
  * eksik değer analizi

2. **Ön işleme / pipeline**

* Kategorik değişkenler: one-hot / label encoding (yaklaşım seçilebilir)
* Eksik değerler: imputation (mean/median/mode)
* Ölçekleme: standardization/min-max scaling (algoritmaya göre)
* Train/Test split: sabit seed ile tekrar üretilebilir bölme

3. **Algoritma seçimi + hiperparametre ayarı (ml_experiments)**

* Kullanıcı bir algoritma seçer.
* UI; o algoritmaya ait hiperparametreleri form olarak açar.
* Kullanıcı:

  * manuel değer girer, veya
  * “default/preset” seçer, veya
  * otomatik arama (grid/random) başlatır (varsa)

4. **Eğitim**

* Eğitim işi uzun sürebileceği için arka planda worker’a (Celery) devredilir.
* Realtime modülü ile kullanıcı:

  * canlı log
  * yüzde ilerleme
  * “tamamlandı/başarısız” durumunu anlık görür

5. **Değerlendirme**

* Eğitim bitince sistem hem train hem test üzerinde:

  * tahmin üretir
  * metrikleri hesaplar
  * rapor ekranına işler
* Dashboard modülü; deneyler arası karşılaştırma sunar.

---

## Model Eğitim ve Değerlendirme Mantığı

### Deney (Experiment) kavramı

Bir “Experiment” tipik olarak şunları içerir:

* bağlandığı proje (`projects`)
* dataset (orijinal + işlenmiş sürüm)
* algoritma adı
* hiperparametre sözlüğü
* eğitim zamanı, seed, split oranı
* model artefact yolu (kaydedilen dosya)
* train/test metrikleri
* loglar

### Algoritmalar ve Hiperparametreler (genel çerçeve)

> Aşağıdaki algoritma/hiperparametre örnekleri; **klasik ML platformlarında** standardtır. Sizin projede birebir bu liste olmayabilir; amaç “platformda nasıl modellendiğini” açıklamaktır.

**Sınıflandırma örnekleri**

* Logistic Regression: `C`, `penalty`, `solver`, `max_iter`
* SVM: `C`, `kernel`, `gamma`
* Random Forest: `n_estimators`, `max_depth`, `min_samples_split`
* Gradient Boosting: `learning_rate`, `n_estimators`, `max_depth`
* KNN: `n_neighbors`, `weights`, `metric`
* Naive Bayes: `var_smoothing` vb.

**Regresyon örnekleri**

* Linear/Ridge/Lasso: `alpha`, `fit_intercept`
* RandomForestRegressor: `n_estimators`, `max_depth`
* XGBoost/LightGBM/CatBoost (varsa): learning rate, depth, estimators, regularization vb.

### Metrikler (genel)

**Sınıflandırma**

* Accuracy
* Precision / Recall / F1 (macro/micro/weighted)
* ROC-AUC (binary/multi)
* Confusion Matrix

**Regresyon**

* MAE, MSE, RMSE
* R²
* MAPE (uygunsa)

### Tek tıkla eğitim “neden önemlidir?”

* Kullanıcı; modelleme ayrıntılarına gömülmeden hızlı deney yapar.
* Hiperparametreler standard bir şema ile tutulduğu için:

  * deney karşılaştırması kolaylaşır
  * raporlama standartlaşır
  * yeniden üretilebilirlik sağlanır

---

## Anket (Human Evaluation) Modülü

Repo içinde `polls/` klasörünün bulunması; platformun “anket” odaklı bir modül taşıdığını gösterir. ([GitHub][1])
Bu modülün hedefi: **modelin gerçek insanlar üzerindeki performansını ölçmek**.

### Neden sadece offline metrik yetmez?

* Offline metrikler “etiketli test datasına göre” skor verir.
* Gerçek hayatta:

  * kullanıcı algısı
  * açıklanabilirlik ihtiyacı
  * güven duygusu
  * hata toleransı
    gibi faktörler devreye girer.

### Önerilen anket akışı (platform hedefiyle uyumlu)

1. Kullanıcı bir **Experiment** seçer.
2. Sistem; test setinden (veya özel seçilmiş örneklerden) bir “anket havuzu” oluşturur:

   * örnek girdi
   * model tahmini
   * (varsa) gerçek etiket
3. Anket soruları:

   * “Model tahmini sizce doğru mu?”
   * “Bu tahmine güveniyor musunuz? (1–5)”
   * “Neden?” (opsiyonel serbest metin)
4. Katılımcı yanıtları DB’de saklanır.
5. Dashboard; insan değerlendirmesi metriklerini üretir:

   * onay oranı
   * güven ortalaması
   * en çok hata raporlanan örnekler
   * örüntü analizi (hangi sınıfta daha çok hata vb.)

### Anket çıktılarının projeye katkısı

* Modelin zayıf kaldığı örnekleri “hard negatives” olarak işaretleyip veri setini iyileştirme
* Yeni özellik ekleme / preprocessing iyileştirme için kanıt üretme
* Uygulama senaryosuna göre threshold ayarlama (özellikle classification)

---

## Realtime (Canlı Log/İlerleme) Mantığı

Repo içinde `realtime/` klasörü olması; eğitim gibi uzun işler için canlı güncelleme hedefini işaret eder. ([GitHub][1])

### Tipik tasarım

* Eğitim işi worker’da çalışır.
* İş ilerledikçe:

  * log satırları
  * yüzde ilerleme
  * etap bilgisi (data prep / train / eval / save)
    UI’a iletilir.
* UI tarafında kullanıcı sayfayı yenilemeden süreci izler.

### Bu neden kritik?

* Uzun süren job’larda kullanıcı “çalışıyor mu?” stresinden kurtulur.
* Hata olursa log anında görünür, debug süresi düşer.
* Eğitim tamamlanınca otomatik olarak metrik ekranına yönlendirme yapılabilir.

---

## Sık Karşılaşılan Sorunlar

### 1) Port çakışması

* `docker-compose.yml` içinde host portları kontrol edin.
* Aynı port başka bir uygulama tarafından kullanılıyorsa değiştirin.

### 2) Migration hataları

* İlk kurulumda sıklıkla:

  * DB boş değilse
  * eski migration kalıntıları varsa
    hata alabilirsiniz.
* Çözüm yaklaşımı:

  * volume’ları temizleyip yeniden başlatmak (geliştirme ortamında)
  * migration’ları sırayla uygulamak

### 3) Statik dosyalar görünmüyor

* Nginx kullanıyorsanız:

  * `collectstatic` çalışmış olmalı
  * Nginx conf doğru path’i göstermeli (`nginx/conf.d`) ([GitHub][1])

### 4) Celery job’ları çalışmıyor / kuyruğa düşüyor ama bitmiyor

* Broker (muhtemelen Redis) ayakta mı?
* Worker konteyneri çalışıyor mu?
* `.env` içinde broker URL doğru mu?

---

## Geliştirme Notları ve Yol Haritası

### Geliştirme için öneriler

* Deney kayıtlarını “tam tekrar üretilebilir” yapmak için:

  * random seed’i her yerde sabitleyin
  * preprocessing adımlarını pipeline olarak serialize edin
* Model artefact yönetimi:

  * model dosyalarını versiyonlayın (experiment id ile)
  * indirme/yeniden yükleme (inference) akışı ekleyin
* Human evaluation kalitesini artırmak için:

  * katılımcı demografisi (opsiyonel)
  * “golden question” ile anket kalibrasyonu
  * yanıt tutarlılığı kontrolü

### Yol haritası fikirleri

* AutoML modülü (grid/random search + early stopping)
* Model açıklanabilirliği (SHAP/LIME)
* Veri drift / model drift izleme
* Anket sonuçlarına göre aktif öğrenme (active learning) döngüsü

---

[1]: https://github.com/batuhnoztrkk/mlplatform "GitHub - batuhnoztrkk/mlplatform: 2025-2026 Dönemi İleri Makine Öğrenimi dersi için yapılmıştır. Batuhan Öztürk 202585151028"

[2]: https://github.com/batuhnoztrkk/ "GitHub - Batuhan Öztürk Profil"