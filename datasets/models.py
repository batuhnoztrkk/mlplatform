from django.db import models
from django.utils import timezone

from projects.models import Project


class Dataset(models.Model):
    """
    Her proje için ana dataset bilgisini tutan model.
    Bir projeye ait orijinal CSV dosyası ve genel durum bilgisi burada durur.
    """

    STATUS_EMPTY = "EMPTY"
    STATUS_UPLOADED = "UPLOADED"
    STATUS_PROCESSED = "PROCESSED"
    STATUS_READY = "READY"

    STATUS_CHOICES = [
        (STATUS_EMPTY, "Boş"),
        (STATUS_UPLOADED, "Yüklendi"),
        (STATUS_PROCESSED, "İşleniyor"),
        (STATUS_READY, "Modellemeye Hazır"),
    ]

    project = models.OneToOneField(
        Project,
        on_delete=models.CASCADE,
        related_name="dataset",
        verbose_name="Proje",
    )
    original_file = models.FileField(
        upload_to="datasets/original/",
        null=True,
        blank=True,
        verbose_name="Orijinal CSV Dosyası",
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default=STATUS_EMPTY,
        verbose_name="Durum",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Oluşturulma Tarihi")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Güncellenme Tarihi")

    class Meta:
        verbose_name = "Veri Seti"
        verbose_name_plural = "Veri Setleri"

    def __str__(self):
        return f"{self.project.name} - Ana Veri Seti"


class DatasetVersion(models.Model):
    """
    Aynı dataset üzerinde farklı ön işleme / feature engineering adımlarının
    uygulandığı versiyonlar. Varsayılan olarak her projede tek aktif versiyon
    olacak ama ileride çoğaltılabilir.
    """

    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        related_name="versions",
        verbose_name="Veri Seti",
    )
    name = models.CharField(
        max_length=255,
        default="Varsayılan Versiyon",
        verbose_name="Versiyon Adı",
    )
    description = models.TextField(
        blank=True,
        verbose_name="Açıklama",
    )
    is_active = models.BooleanField(
        default=True,
        verbose_name="Aktif Versiyon mu?",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Oluşturulma Tarihi")

    class Meta:
        verbose_name = "Veri Seti Versiyonu"
        verbose_name_plural = "Veri Seti Versiyonları"

    def __str__(self):
        return f"{self.dataset.project.name} - {self.name}"


class LabelConfig(models.Model):
    """
    Etiket (label) sütunu ve bu sütundaki değerlerin 0/1'e nasıl dönüştürüldüğüne
    dair konfigürasyon.
    """

    dataset_version = models.OneToOneField(
        DatasetVersion,
        on_delete=models.CASCADE,
        related_name="label_config",
        verbose_name="Veri Seti Versiyonu",
    )
    label_column = models.CharField(max_length=255, verbose_name="Etiket Sütunu Adı")
    positive_values = models.JSONField(
        default=list,
        verbose_name="Pozitif (1) Sayılacak Değerler",
        help_text="Örn: ['1', 'True', 'Evet']",
    )
    negative_values = models.JSONField(
        default=list,
        verbose_name="Negatif (0) Sayılacak Değerler",
        help_text="Örn: ['0', 'False', 'Hayır']",
    )
    is_applied = models.BooleanField(
        default=False,
        verbose_name="Dönüşüm Uygulandı mı?",
    )
    applied_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Uygulanma Tarihi",
    )

    class Meta:
        verbose_name = "Etiket Konfigürasyonu"
        verbose_name_plural = "Etiket Konfigürasyonları"

    def __str__(self):
        return f"{self.dataset_version} - Label Ayarları"


class PreprocessingConfig(models.Model):
    """
    Metinsel sütunların vektöre çevrilmesi gibi ön işleme adımlarının
    konfigürasyon bilgisi.
    """

    ENCODER_ONE_HOT = "ONE_HOT"
    ENCODER_HYBRID = "HYBRID"
    ENCODER_NONE = "NONE"

    ENCODER_CHOICES = [
        (ENCODER_ONE_HOT, "One-Hot Encoding"),
        (ENCODER_HYBRID, "Hybrid (Label + Frequency)"),
        (ENCODER_NONE, "Encoder Yok"),
    ]

    dataset_version = models.OneToOneField(
        DatasetVersion,
        on_delete=models.CASCADE,
        related_name="preprocessing_config",
        verbose_name="Veri Seti Versiyonu",
    )
    text_columns = models.JSONField(
        default=list,
        verbose_name="Metinsel Sütunlar",
        help_text="Vektöre çevrilecek string sütun listesi.",
    )
    encoder_type = models.CharField(
        max_length=20,
        choices=ENCODER_CHOICES,
        default=ENCODER_ONE_HOT,
        verbose_name="Encoder Tipi",
    )
    is_applied = models.BooleanField(
        default=False,
        verbose_name="Uygulandı mı?",
    )
    applied_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Uygulanma Tarihi",
    )

    processed_file = models.FileField(
        upload_to="datasets/preprocessed/",
        null=True,
        blank=True,
        verbose_name="Vektörleştirilmiş CSV"
    )

    class Meta:
        verbose_name = "Ön İşleme Konfigürasyonu"
        verbose_name_plural = "Ön İşleme Konfigürasyonları"

    def __str__(self):
        return f"{self.dataset_version} - Preprocessing"

class ImbalanceMethod(models.TextChoices):
    NONE = "NONE", "Dengeleme Yok"
    RANDOM_UNDERSAMPLE = "RANDOM_UNDERSAMPLE", "Rastgele Az Örnekleme"
    RANDOM_OVERSAMPLE = "RANDOM_OVERSAMPLE", "Rastgele Çok Örnekleme"
    SYSTEMATIC_UNDERSAMPLE = "SYSTEMATIC_UNDERSAMPLE", "Sistematik Örnekleme"

class FeatureEngineeringConfig(models.Model):
    """
    Feature selection / extraction adımlarının ayarlarını ve sonuçlarını tutan model.
    """

    dataset_version = models.OneToOneField(
        DatasetVersion,
        on_delete=models.CASCADE,
        related_name="feature_config",
        verbose_name="Veri Seti Versiyonu",
    )
    selection_methods = models.JSONField(
        default=dict,
        verbose_name="Feature Selection Yöntemleri",
        help_text="Örn: {'variance_threshold': {'threshold': 0.01}}",
    )
    extraction_methods = models.JSONField(
        default=dict,
        verbose_name="Feature Extraction Yöntemleri",
        help_text="Örn: {'pca': {'n_components': 10}}",
    )
    selected_features = models.JSONField(
        default=list,
        verbose_name="Seçilen Özellikler",
    )
    is_applied = models.BooleanField(
        default=False,
        verbose_name="Uygulandı mı?",
    )
    applied_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Uygulanma Tarihi",
    )

    processed_file = models.FileField(
        upload_to="datasets/features/",
        null=True,
        blank=True,
        help_text="Özellik mühendisliği sonrası üretilen işlenmiş veri seti (CSV).",
    )

    imbalance_method = models.CharField(
        max_length=32,
        choices=ImbalanceMethod.choices,
        default=ImbalanceMethod.NONE,
        help_text="Sınıf dengesizliği için kullanılacak örnekleme yöntemi.",
    )
    imbalance_target_ratio = models.FloatField(
        null=True,
        blank=True,
        help_text="Minority / Majority oranı (1.0 = tam dengeli).",
    )
    imbalance_random_state = models.IntegerField(
        null=True,
        blank=True,
        help_text="Örnekleme için random seed (tekrarlanabilirlik).",
    )

    class Meta:
        verbose_name = "Özellik Mühendisliği Konfigürasyonu"
        verbose_name_plural = "Özellik Mühendisliği Konfigürasyonları"

    def __str__(self):
        return f"{self.dataset_version} - Feature Engineering"

class FeatureEngineeringSummary(models.Model):
    dataset_version = models.OneToOneField(
        DatasetVersion,
        on_delete=models.CASCADE,
        related_name="feature_summary"
    )

    row_count = models.IntegerField(default=0)
    column_count = models.IntegerField(default=0)
    missing_cells = models.IntegerField(default=0)

    preview_columns = models.JSONField(default=list)
    preview_sample = models.JSONField(default=list)

    class_balance = models.JSONField(default=dict)  # {"0": n, "1": m}

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Feature Summary v{self.dataset_version.id}"
    
class SplitConfig(models.Model):
    """
    Train-test bölme ve değerlendirme stratejilerine dair temel ayarlar.
    Cross-validation, holdout, resubstitution gibi stratejiler burada tutulur.
    """

    STRATEGY_HOLDOUT = "HOLDOUT"
    STRATEGY_CV = "CROSS_VALIDATION"
    STRATEGY_RESUB = "RESUB"

    STRATEGY_CHOICES = [
        (STRATEGY_HOLDOUT, "Holdout (Train/Test)"),
        (STRATEGY_CV, "K-Fold Cross-Validation"),
        (STRATEGY_RESUB, "Resubstitution"),
    ]

    dataset_version = models.OneToOneField(
        DatasetVersion,
        on_delete=models.CASCADE,
        related_name="split_config",
        verbose_name="Veri Seti Versiyonu",
    )
    strategy = models.CharField(
        max_length=32,
        choices=STRATEGY_CHOICES,
        default=STRATEGY_HOLDOUT,
        verbose_name="Değerlendirme Stratejisi",
    )
    test_size = models.FloatField(
        default=0.2,
        verbose_name="Test Oranı",
        help_text="0 ile 1 arasında bir oran. Örn: 0.2 = %%20 test.",
    )
    n_splits = models.IntegerField(
        null=True,
        blank=True,
        verbose_name="K-Fold Sayısı",
        help_text="Sadece cross-validation için geçerlidir.",
    )
    shuffle = models.BooleanField(
        default=True,
        verbose_name="Karıştır (shuffle)?",
    )
    stratify = models.BooleanField(
        default=True,
        verbose_name="Sınıf Dengesini Koru (stratify)?",
    )
    random_state = models.IntegerField(
        null=True,
        blank=True,
        verbose_name="Rastgelelik Tohumu (random_state)",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Oluşturulma Tarihi")

    train_file = models.FileField(
        upload_to="datasets/splits/",
        null=True,
        blank=True,
        help_text="Holdout train set CSV dosyası.",
    )
    test_file = models.FileField(
        upload_to="datasets/splits/",
        null=True,
        blank=True,
        help_text="Holdout test set CSV dosyası.",
    )

    train_class_balance = models.JSONField(default=dict, blank=True)
    test_class_balance = models.JSONField(default=dict, blank=True)

    class Meta:
        verbose_name = "Bölme (Split) Konfigürasyonu"
        verbose_name_plural = "Bölme (Split) Konfigürasyonları"

    def __str__(self):
        return f"{self.dataset_version} - Split Ayarları"


class DatasetSummary(models.Model):
    """
    Veri setine dair temel özet bilgileri ve grafikler için
    kullanılacak metadata'yı tutan model.
    """

    dataset_version = models.OneToOneField(
        DatasetVersion,
        on_delete=models.CASCADE,
        related_name="summary",
        verbose_name="Veri Seti Versiyonu",
    )
    row_count = models.IntegerField(default=0, verbose_name="Satır Sayısı")
    column_count = models.IntegerField(default=0, verbose_name="Sütun Sayısı")
    missing_cells = models.IntegerField(
        default=0,
        verbose_name="Eksik Değer Hücre Sayısı",
    )
    class_balance = models.JSONField(
        default=dict,
        verbose_name="Sınıf Dağılımı",
        help_text="Örn: {'0': 120, '1': 80}",
    )
    preview_columns = models.JSONField(
        default=list,
        verbose_name="Önizleme Sütunları",
    )
    preview_sample = models.JSONField(
        default=list,
        verbose_name="Önizleme Satırları",
        help_text="UI'da tablo önizleme için küçük bir örnek.",
    )
    charts_meta = models.JSONField(
        default=dict,
        verbose_name="Grafik Metadata",
        help_text="Histogram, bar chart vb. için hazır veri.",
    )
    updated_at = models.DateTimeField(
        default=timezone.now,
        verbose_name="Güncellenme Tarihi",
    )

    class Meta:
        verbose_name = "Veri Seti Özeti"
        verbose_name_plural = "Veri Seti Özetleri"

    def __str__(self):
        return f"{self.dataset_version} - Özet Bilgiler"

class ColumnSelectionConfig(models.Model):
    """
    Kullanılacak sütunları ve basit kategorik -> sayısal dönüşümleri tutar.
    Oluşturulan ara CSV, sonraki tüm dataset işlemleri için temel dosya olarak kullanılır.
    """

    dataset_version = models.OneToOneField(
        DatasetVersion,
        on_delete=models.CASCADE,
        related_name="column_config",
        verbose_name="Veri Seti Versiyonu",
    )

    included_columns = models.JSONField(
        default=list,
        blank=True,
        verbose_name="Kullanılacak Sütunlar",
        help_text="Boş ise tüm sütunlar kullanılacak gibi değerlendirilir.",
    )

    # Örn: {"Gender": {"Male": 0, "Female": 1}}
    categorical_mappings = models.JSONField(
        default=dict,
        blank=True,
        verbose_name="Kategorik Dönüşümler",
        help_text="Örn: {'Gender': {'Male': 0, 'Female': 1}}",
    )

    processed_file = models.FileField(
        upload_to="datasets/columns/",
        null=True,
        blank=True,
        help_text="Sadece seçili sütunları ve kategorik mapping uygulanmış veriyi içeren CSV.",
    )

    is_applied = models.BooleanField(
        default=False,
        verbose_name="Uygulandı mı?",
    )
    applied_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Uygulanma Tarihi",
    )

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Oluşturulma Tarihi")

    class Meta:
        verbose_name = "Sütun Seçimi Konfigürasyonu"
        verbose_name_plural = "Sütun Seçimi Konfigürasyonları"

    def __str__(self):
        return f"{self.dataset_version} - Sütun Seçimi"