from django.db import models
from django.utils import timezone

from projects.models import Project
from datasets.models import DatasetVersion, SplitConfig


class Algorithm(models.TextChoices):
    """
    Desteklenen algoritmaların ana enum'u.
    Buradaki key'ler hem DB tarafında hem de
    eğitim task'lerinde ve URL'lerde kullanılacak.
    """
    # LINEAR_REGRESSION = "linear_regression", "Lineer Regresyon"
    LOGISTIC_REGRESSION = "logistic_regression", "Lojistik Regresyon"
    KNN = "knn", "k-En Yakın Komşu"
    SVM = "svm", "Destek Vektör Makineleri"
    DECISION_TREE = "decision_tree", "Karar Ağacı"
    RANDOM_FOREST = "random_forest", "Rastgele Ormanlar"
    GRADIENT_BOOSTING = "gradient_boosting", "Genel Gradient Boosting"
    XGBOOST = "xgboost", "XGBoost"
    LIGHTGBM = "lightgbm", "LightGBM"
    CATBOOST = "catboost", "CatBoost"
    NEURAL_NETWORK = "neural_network", "Yapay Sinir Ağı"


class ModelConfig(models.Model):
    """
    Bir proje + algoritma için belirli bir hiperparametre kombinasyonunu temsil eder.
    Örnek: "L2 C=1.0", "Derinlik=5, Ağaç=200" gibi.
    """

    project = models.ForeignKey(
        Project,
        on_delete=models.CASCADE,
        related_name="model_configs",
    )
    algorithm = models.CharField(
        max_length=64,
        choices=Algorithm.choices,
    )
    name = models.CharField(
        max_length=200,
    )
    description = models.TextField(
        blank=True,
        help_text="İsteğe bağlı açıklama; bu konfigürasyonda neyin değiştiğini anlatmak için.",
    )
    hyperparameters = models.JSONField(
        default=dict,
        help_text="Bu algoritma için kullanılacak hiperparametreler. Python sözlüğü gibi düşün.",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Pasif olan konfigürasyonlar listede görünmez ve toplu eğitimde atlanır.",
    )
    order = models.PositiveIntegerField(
        default=0,
        help_text="Sekme sırasını belirlemek için küçükten büyüğe sıralanır.",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["project", "algorithm", "order", "id"]
        unique_together = ("project", "algorithm", "name")

    def __str__(self):
        return f"{self.project.name} - {self.get_algorithm_display()} - {self.name}"


class ModelRunStatus(models.TextChoices):
    """
    Model eğitim koşusunun durumu.
    """

    PENDING = "PENDING", "Beklemede"
    RUNNING = "RUNNING", "Çalışıyor"
    SUCCESS = "SUCCESS", "Başarılı"
    FAILED = "FAILED", "Hata"


class ModelRun(models.Model):
    """
    Bir ModelConfig'in belirli bir dataset + split ayarlarıyla
    koşulmuş tek seferlik eğitimini temsil eder.
    """

    config = models.ForeignKey(
        ModelConfig,
        on_delete=models.CASCADE,
        related_name="runs",
    )
    dataset_version = models.ForeignKey(
        DatasetVersion,
        on_delete=models.PROTECT,
        related_name="model_runs",
        help_text="Bu koşuda kullanılan dataset versiyonu.",
    )
    split_config = models.ForeignKey(
        SplitConfig,
        on_delete=models.PROTECT,
        related_name="model_runs",
        help_text="Train/Test ayrımı için kullanılan split ayarı.",
    )

    status = models.CharField(
        max_length=16,
        choices=ModelRunStatus.choices,
        default=ModelRunStatus.PENDING,
    )
    error_message = models.TextField(
        blank=True,
        help_text="Koşu sırasında hata oluşursa basit hata mesajı burada tutulur.",
    )

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )
    finished_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Run #{self.id} - {self.config}"

    @property
    def duration(self):
        """
        Eğitim süresini saniye cinsinden döndürür.
        """
        if self.started_at and self.finished_at:
            delta = self.finished_at - self.started_at
            return delta.total_seconds()
        return None

    def mark_started(self):
        """
        Eğitim başlangıcında çağrılacak yardımcı fonksiyon.
        """
        self.status = ModelRunStatus.RUNNING
        self.started_at = timezone.now()
        self.save(update_fields=["status", "started_at"])

    def mark_failed(self, message: str):
        """
        Hata durumunda çağrılacak yardımcı fonksiyon.
        """
        self.status = ModelRunStatus.FAILED
        self.error_message = (message or "")[:4000]
        self.finished_at = timezone.now()
        self.save(update_fields=["status", "error_message", "finished_at"])

    def mark_success(self):
        """
        Başarılı eğitim sonunda çağrılacak yardımcı fonksiyon.
        """
        self.status = ModelRunStatus.SUCCESS
        self.finished_at = timezone.now()
        self.save(update_fields=["status", "finished_at"])


class MetricScope(models.TextChoices):
    """
    Metriklerin hangi veri seti için hesaplandığını belirtir.
    """

    TRAIN = "TRAIN", "Train"
    TEST = "TEST", "Test"


class ModelMetrics(models.Model):
    """
    Train ve Test için ayrı ayrı tutulacak metrikler.
    TP, TN, FP, FN yanında temel ikili sınıflandırma metrikleri yer alır.
    """

    run = models.ForeignKey(
        ModelRun,
        on_delete=models.CASCADE,
        related_name="metrics",
    )
    scope = models.CharField(
        max_length=8,
        choices=MetricScope.choices,
    )

    # Confusion matrix elemanları
    tp = models.PositiveIntegerField(default=0)
    tn = models.PositiveIntegerField(default=0)
    fp = models.PositiveIntegerField(default=0)
    fn = models.PositiveIntegerField(default=0)

    # Temel metrikler
    accuracy = models.FloatField(null=True, blank=True)
    precision = models.FloatField(null=True, blank=True)
    recall = models.FloatField(null=True, blank=True)          # sensitivity
    specificity = models.FloatField(null=True, blank=True)
    f1_score = models.FloatField(null=True, blank=True)
    kappa = models.FloatField(null=True, blank=True)
    roc_auc = models.FloatField(null=True, blank=True)
    log_loss = models.FloatField(null=True, blank=True)
    balanced_accuracy = models.FloatField(null=True, blank=True)

    roc_curve = models.ImageField(upload_to="roc_curves/", null=True, blank=True)
    confusion_matrix_img = models.ImageField(upload_to="cm_images/", null=True, blank=True)


    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("run", "scope")
        ordering = ["run", "scope"]

    def __str__(self):
        return f"{self.run} - {self.get_scope_display()}"


def model_file_upload_to(instance, filename: str) -> str:
    """
    Eğitim sonrası kaydedilen model dosyalarının nereye yazılacağını belirler.
    Proje ve algoritma bazlı klasör yapısı kullanıyoruz.
    """
    config = instance.run.config
    project_slug = config.project.slug
    algorithm = config.algorithm
    return f"models/{project_slug}/{algorithm}/run_{instance.run_id}/{filename}"


def artifact_image_upload_to(instance, filename: str) -> str:
    """
    Confusion matrix / ROC grafiklerinin kayıt yolu.
    """
    config = instance.run.config
    project_slug = config.project.slug
    algorithm = config.algorithm
    return f"models/{project_slug}/{algorithm}/run_{instance.run_id}/plots/{filename}"


class ModelArtifacts(models.Model):
    """
    Tek bir run'a ait model ve görsel çıktıları (artifact) tutar.
    Örnek: pickle/joblib model dosyası, confusion matrix görseli, ROC eğrisi vb.
    """

    run = models.OneToOneField(
        ModelRun,
        on_delete=models.CASCADE,
        related_name="artifacts",
    )
    model_file = models.FileField(
        upload_to=model_file_upload_to,
        blank=True,
        null=True,
        help_text="Eğitilmiş modelin joblib/pickle dosyası.",
    )

    # Görseller (genelde test set için kullanılacak)
    confusion_matrix_image = models.ImageField(
        upload_to=artifact_image_upload_to,
        blank=True,
        null=True,
        help_text="Test seti için üretilmiş confusion matrix grafiği.",
    )
    roc_curve_image = models.ImageField(
        upload_to=artifact_image_upload_to,
        blank=True,
        null=True,
        help_text="Test seti için ROC eğrisi grafiği.",
    )

    # İleride JS ile çizim yapmak istersek nokta verilerini de saklayabiliriz.
    roc_curve_data = models.JSONField(
        default=dict,
        blank=True,
        help_text="ROC eğrisinin nokta verileri (fpr, tpr listeleri) için isteğe bağlı alan.",
    )
    pr_curve_data = models.JSONField(
        default=dict,
        blank=True,
        help_text="Precision-Recall eğrisinin nokta verileri için isteğe bağlı alan.",
    )

    code_snippet = models.JSONField(
        default=list,
        blank=True,
        help_text="Model oluşturma ve kullanımına dair kod satırları."
    )

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Artifacts for {self.run}"
