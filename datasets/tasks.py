import pandas as pd
from django.core.files.base import ContentFile
from sklearn.feature_selection import VarianceThreshold
from sklearn.decomposition import PCA
from celery import shared_task
from django.utils import timezone
from sklearn.model_selection import train_test_split
from core.tasks import ProgressTask
import logging
from .models import (
    Dataset,
    DatasetSummary,
    LabelConfig,
    FeatureEngineeringConfig,
    SplitConfig,
    FeatureEngineeringSummary,
    ColumnSelectionConfig,
    PreprocessingConfig,
)
from .utils import build_dataset_summary
logger = logging.getLogger(__name__)


@shared_task(bind=True, base=ProgressTask)
def recompute_label_distribution_task(self, label_config_id: int):
    """
    LabelConfig’e göre veri setinin etiket dağılımını (0/1 adetleri) ve
    basit bir histogram metadata'sını hesaplar. Sonuçları DatasetSummary içine yazar.
    """
    logger.info("recompute_label_distribution_task başladı (label_config_id=%s)", label_config_id)

    try:
        label_config = LabelConfig.objects.select_related(
            "dataset_version", "dataset_version__dataset", "dataset_version__dataset__project"
        ).get(id=label_config_id)
        logger.debug(
            "LabelConfig bulundu (id=%s, dataset_version_id=%s, project_id=%s)",
            label_config.id,
            label_config.dataset_version_id,
            label_config.dataset_version.dataset.project_id,
        )
    except LabelConfig.DoesNotExist:
        logger.warning("LabelConfig bulunamadı, işlem sonlandırılıyor. (id=%s)", label_config_id)
        return

    dataset = label_config.dataset_version.dataset
    project = dataset.project
    project_id = project.id

    self.send_progress(project_id, 5, "Etiket dağılımı hesaplanıyor...", step="label_distribution")
    logger.info("Proje için etiket dağılımı hesaplanıyor (project_id=%s, dataset_id=%s)", project_id, dataset.id)

    # Önce preprocessing sonucu CSV, sonra column_config, sonra orijinal
    file_field = None
    try:
        preprocessing_config = label_config.dataset_version.preprocessing_config
    except PreprocessingConfig.DoesNotExist:
        preprocessing_config = None

    if preprocessing_config and preprocessing_config.is_applied and preprocessing_config.processed_file:
        file_field = preprocessing_config.processed_file
        logger.info(
            "Etiket dağılımı için PreprocessingConfig.processed_file kullanılacak. (path=%s)",
            file_field.path,
        )
    else:
        try:
            column_config = label_config.dataset_version.column_config
        except ColumnSelectionConfig.DoesNotExist:
            column_config = None

        if column_config and column_config.is_applied and column_config.processed_file:
            file_field = column_config.processed_file
            logger.info(
                "Etiket dağılımı için ColumnSelectionConfig.processed_file kullanılacak. (path=%s)",
                file_field.path,
            )
        else:
            file_field = dataset.original_file

    if not file_field:
        logger.error(
            "Etiket dağılımı için kullanılabilir CSV dosyası bulunamadı. (dataset_id=%s)", dataset.id
        )
        self.send_progress(project_id, 100, "Etiket dağılımı için dosya bulunamadı.", step="label_distribution")
        return

    file_path = file_field.path
    logger.debug("Etiket dağılımı için CSV okunacak dosya yolu: %s", file_path)

    try:
        df = pd.read_csv(file_path)
        logger.info("CSV dosyası başarıyla okundu. Satır sayısı: %s, Sütun sayısı: %s", df.shape[0], df.shape[1])
    except Exception:
        logger.exception("CSV dosyası okunurken hata oluştu. (path=%s)", file_path)
        self.send_progress(project_id, 100, "CSV dosyası okunurken hata oluştu.", step="label_distribution")
        return

    col = label_config.label_column
    if col not in df.columns:
        logger.error(
            "Etiket sütunu CSV'de bulunamadı. label_column=%s, mevcut_sütunlar=%s",
            col,
            list(df.columns),
        )
        self.send_progress(project_id, 100, "Etiket sütunu CSV'de bulunamadı.", step="label_distribution")
        return

    logger.debug("Etiket sütunu bulundu: %s", col)

    # Değerleri string'e çevirip normalize et
    series = df[col].astype(str).str.strip()
    logger.debug("Etiket sütunundaki toplam örnek sayısı: %s", len(series))

    positive_set = set(label_config.positive_values)
    negative_set = set(label_config.negative_values)
    logger.info(
        "Label mapping setleri hazırlandı. positive_values=%s, negative_values=%s",
        positive_set,
        negative_set,
    )

    mapped = []
    for v in series:
        if v in positive_set:
            mapped.append(1)
        elif v in negative_set:
            mapped.append(0)
        else:
            mapped.append(None)

    # 0/1 dağılımı
    total_zeros = sum(1 for v in mapped if v == 0)
    total_ones = sum(1 for v in mapped if v == 1)
    total_unknown = sum(1 for v in mapped if v is None)

    logger.info(
        "Etiket dağılımı hesaplandı. 0 sayısı: %s, 1 sayısı: %s, tanınmayan değer sayısı: %s",
        total_zeros,
        total_ones,
        total_unknown,
    )

    class_balance = {
        "0": int(total_zeros),
        "1": int(total_ones),
    }

    # Basit histogram metadata'sı
    max_count = max(total_zeros, total_ones, 1)
    bars = [
        {
            "label": "0",
            "count": int(total_zeros),
            "height": int(total_zeros / max_count * 100),
        },
        {
            "label": "1",
            "count": int(total_ones),
            "height": int(total_ones / max_count * 100),
        },
    ]
    charts_meta = {
        "label_histogram": {
            "bars": bars,
            "updated_at": timezone.now().isoformat(),
        }
    }

    logger.debug("Histogram metadata hazırlandı: %s", charts_meta)

    # Summary kaydını güncelle
    summary, _created = DatasetSummary.objects.get_or_create(
        dataset_version=label_config.dataset_version
    )
    if _created:
        logger.info(
            "DatasetSummary nesnesi yeni oluşturuldu. (dataset_version_id=%s)",
            label_config.dataset_version_id,
        )
    else:
        logger.info(
            "Mevcut DatasetSummary güncellenecek. (dataset_version_id=%s)",
            label_config.dataset_version_id,
        )

    summary.class_balance = class_balance
    summary.charts_meta.update(charts_meta)
    summary.save(update_fields=["class_balance", "charts_meta", "updated_at"])
    logger.info("DatasetSummary başarıyla güncellendi. (summary_id=%s)", summary.id)

    self.send_progress(
        project_id,
        100,
        "Etiket dağılımı ve histogram başarıyla güncellendi.",
        step="label_distribution",
    )
    logger.info("recompute_label_distribution_task başarıyla tamamlandı. (label_config_id=%s)", label_config_id)

def _apply_imbalance_sampling(df: pd.DataFrame,
                              label_col: str,
                              method: str,
                              target_ratio: float | None,
                              random_state: int,
                              logger) -> pd.DataFrame:
    """
    Basit örnekleme yöntemleriyle sınıf dengesizliğini azaltır.

    target_ratio: minority / majority hedef oranı.
      - 1.0  => tam dengeli (az sınıf ve çok sınıf eşit sayıda)
      - 0.5  => minority, majority'nin yarısı kadar
    """
    value_counts = df[label_col].value_counts(dropna=False)
    if len(value_counts) != 2:
        logger.warning(
            "Imbalance örnekleme için iki sınıflı etiket gerekli. Mevcut sınıflar: %s",
            value_counts.to_dict(),
        )
        return df

    majority_class = value_counts.idxmax()
    minority_class = value_counts.idxmin()
    maj_count = int(value_counts[majority_class])
    min_count = int(value_counts[minority_class])

    logger.info(
        "Imbalance başlangıç dağılımı: majority=%s (class=%s), minority=%s (class=%s)",
        maj_count,
        majority_class,
        min_count,
        minority_class,
    )

    if maj_count == 0 or min_count == 0:
        logger.warning(
            "Tek sınıf bulundu (majority=%s, minority=%s). Imbalance örnekleme atlanıyor.",
            maj_count,
            min_count,
        )
        return df

    # Çok hafif dengesizliklerde dokunmayabiliriz (isteğe bağlı)
    current_ratio = min_count / maj_count
    if current_ratio >= 0.8 and (not target_ratio or target_ratio >= current_ratio):
        logger.info(
            "Sınıf dağılımı zaten nispeten dengeli (minority/majority=%.3f). Imbalance örnekleme uygulanmadı.",
            current_ratio,
        )
        return df

    if not target_ratio or target_ratio <= 0:
        target_ratio = 1.0

    minority_df = df[df[label_col] == minority_class]
    majority_df = df[df[label_col] == majority_class]

    if method == "RANDOM_UNDERSAMPLE":
        # minority / new_majority ≈ target_ratio  => new_majority = minority / target_ratio
        desired_majority = int(round(min_count / target_ratio))
        desired_majority = max(min_count, min(desired_majority, maj_count))

        logger.info(
            "Random undersampling uygulanıyor. Hedef majority: %s (eski: %s)",
            desired_majority,
            maj_count,
        )

        majority_sample = majority_df.sample(
            n=desired_majority,
            random_state=random_state,
            replace=False,
        )
        balanced_df = pd.concat([majority_sample, minority_df])

    elif method == "RANDOM_OVERSAMPLE":
        # new_minority / majority ≈ target_ratio  => new_minority = majority * target_ratio
        desired_minority = int(round(maj_count * target_ratio))
        desired_minority = max(min_count, desired_minority)

        logger.info(
            "Random oversampling uygulanıyor. Hedef minority: %s (eski: %s)",
            desired_minority,
            min_count,
        )

        minority_sample = minority_df.sample(
            n=desired_minority,
            random_state=random_state,
            replace=True,
        )
        balanced_df = pd.concat([majority_df, minority_sample])

    elif method == "SYSTEMATIC_UNDERSAMPLE":
        desired_majority = int(round(min_count / target_ratio))
        desired_majority = max(min_count, min(desired_majority, maj_count))

        logger.info(
            "Sistematik undersampling uygulanıyor. Hedef majority: %s (eski: %s)",
            desired_majority,
            maj_count,
        )

        # majority_df index sırasına göre her k'ncı örneği al
        step = max(1, maj_count // desired_majority)
        majority_systematic = majority_df.iloc[::step]
        if len(majority_systematic) > desired_majority:
            majority_systematic = majority_systematic.sample(
                n=desired_majority,
                random_state=random_state,
            )
        balanced_df = pd.concat([majority_systematic, minority_df])

    else:
        logger.info("Imbalance yöntemi NONE veya tanımsız, örnekleme yapılmadı. method=%s", method)
        return df

    # Karıştır ve index'i sıfırla
    balanced_df = balanced_df.sample(
        frac=1.0,
        random_state=random_state,
    ).reset_index(drop=True)

    new_counts = balanced_df[label_col].value_counts()
    logger.info(
        "Imbalance sonrası dağılım: %s",
        new_counts.to_dict(),
    )
    return balanced_df

@shared_task(bind=True, base=ProgressTask)
def run_feature_engineering_task(self, feature_config_id: int):
    """
    FeatureEngineeringConfig'e göre gerçek bir feature selection / extraction akışı uygular.
    - CSV'yi okur
    - LabelConfig'e göre etiket sütununu 0/1'e çevirir
    - Numeric kolonlara variance threshold ve/veya PCA uygular
    - Sonuçtaki feature set + label ile yeni bir CSV üretir
    - CSV'yi FeatureEngineeringConfig.processed_file içine yazar
    """
    logger.info("run_feature_engineering_task başladı (feature_config_id=%s)", feature_config_id)

    try:
        fe = FeatureEngineeringConfig.objects.select_related(
            "dataset_version",
            "dataset_version__dataset",
            "dataset_version__dataset__project",
        ).get(id=feature_config_id)
        logger.debug(
            "FeatureEngineeringConfig bulundu (id=%s, dataset_version_id=%s, project_id=%s)",
            fe.id,
            fe.dataset_version_id,
            fe.dataset_version.dataset.project_id,
        )
    except FeatureEngineeringConfig.DoesNotExist:
        logger.warning(
            "FeatureEngineeringConfig bulunamadı, özellik mühendisliği task'i sonlandırılıyor. (id=%s)",
            feature_config_id,
        )
        return

    dataset = fe.dataset_version.dataset
    project = dataset.project
    project_id = project.id

    self.send_progress(project_id, 5, "Özellik mühendisliği başlatılıyor...", step="feature_engineering")
    logger.info(
        "Özellik mühendisliği başlatıldı. (project_id=%s, dataset_id=%s, dataset_version_id=%s)",
        project_id,
        dataset.id,
        fe.dataset_version_id,
    )

    # LabelConfig olmadan anlamlı feature engineering yok
    try:
        label_config = fe.dataset_version.label_config
        logger.debug(
            "LabelConfig bulundu (id=%s, dataset_version_id=%s)", label_config.id, label_config.dataset_version_id
        )
    except LabelConfig.DoesNotExist:
        logger.error(
            "Özellik mühendisliği için LabelConfig bulunamadı. (dataset_version_id=%s)",
            fe.dataset_version_id,
        )
        self.send_progress(project_id, 100, "Etiket yapılandırması bulunamadı.", step="feature_engineering")
        return

    # Önce preprocessing sonucu CSV, sonra sütun konfigürasyonu, yoksa orijinal
    file_field = None

    try:
        preprocessing_config = fe.dataset_version.preprocessing_config
    except PreprocessingConfig.DoesNotExist:
        preprocessing_config = None

    if preprocessing_config and preprocessing_config.is_applied and preprocessing_config.processed_file:
        file_field = preprocessing_config.processed_file
        logger.info(
            "Özellik mühendisliği için PreprocessingConfig.processed_file kullanılacak. (path=%s)",
            file_field.path,
        )
    else:
        try:
            column_config = fe.dataset_version.column_config
        except ColumnSelectionConfig.DoesNotExist:
            column_config = None

        if column_config and column_config.is_applied and column_config.processed_file:
            file_field = column_config.processed_file
            logger.info(
                "Özellik mühendisliği için ColumnSelectionConfig.processed_file kullanılacak. (path=%s)",
                file_field.path,
            )
        else:
            file_field = dataset.original_file

    if not file_field:
        logger.error(
            "Özellik mühendisliği için kullanılabilir CSV dosyası bulunamadı. (dataset_id=%s)",
            dataset.id,
        )
        self.send_progress(project_id, 100, "Özellik mühendisliği için CSV dosyası bulunamadı.", step="feature_engineering")
        return

    file_path = file_field.path
    logger.debug("Özellik mühendisliği için CSV okunacak dosya yolu: %s", file_path)

    try:
        df = pd.read_csv(file_path)
        logger.info(
            "Özellik mühendisliği için CSV dosyası okundu. Satır sayısı: %s, Sütun sayısı: %s",
            df.shape[0],
            df.shape[1],
        )
    except Exception:
        logger.exception("Özellik mühendisliği sırasında CSV dosyası okunurken hata oluştu. (path=%s)", file_path)
        self.send_progress(project_id, 100, "CSV dosyası okunurken hata oluştu.", step="feature_engineering")
        return

    label_col = label_config.label_column
    if label_col not in df.columns:
        logger.error(
            "Etiket sütunu CSV'de bulunamadı. label_column=%s, mevcut_sütunlar=%s",
            label_col,
            list(df.columns),
        )
        self.send_progress(project_id, 100, "Etiket sütunu CSV'de bulunamadı.", step="feature_engineering")
        return

    logger.debug("Etiket sütunu bulundu: %s", label_col)

    # 1) Label'i 0/1'e çevir
    series = df[label_col].astype(str).str.strip()
    logger.debug("Etiket sütunundaki toplam örnek sayısı: %s", len(series))

    positive_set = set(label_config.positive_values)
    negative_set = set(label_config.negative_values)
    logger.info(
        "Label mapping için setler hazırlandı. positive_values=%s, negative_values=%s",
        positive_set,
        negative_set,
    )

    mapped = []
    for v in series:
        if v in positive_set:
            mapped.append(1)
        elif v in negative_set:
            mapped.append(0)
        else:
            mapped.append(None)

    df[label_col] = mapped
    # None olan satırlar eğitim için anlamsız → şimdilik drop
    before_drop = df.shape[0]
    df = df.dropna(subset=[label_col])
    after_drop = df.shape[0]
    logger.info(
        "Etiket sütunu None olan satırlar düşürüldü. Önce: %s, Sonra: %s, Düşen satır sayısı: %s",
        before_drop,
        after_drop,
        before_drop - after_drop,
    )

    # 2) Feature / target ayır
    y = df[label_col]
    X = df.drop(columns=[label_col])
    logger.debug(
        "Feature/Target ayrımı yapıldı. X shape: %s, y uzunluğu: %s", X.shape, len(y)
    )

    # 3) Sadece numeric kolonlara feature selection uygulayalım
    self.send_progress(project_id, 20, "Sayısal özellikler hazırlanıyor...", step="feature_engineering")
    numeric_cols = list(X.select_dtypes(include=["number"]).columns)
    non_numeric_cols = [c for c in X.columns if c not in numeric_cols]

    if non_numeric_cols:
        logger.warning(
            "ONE-HOT sonrası hala non-numeric kolonlar kaldı, bu kolonlar feature set'e eklenmeyecek. non_numeric_cols=%s",
            non_numeric_cols,
        )
    logger.info(
        "Sayısal ve sayısal olmayan sütunlar ayrıldı. numeric_cols=%s, non_numeric_cols=%s",
        numeric_cols,
        non_numeric_cols,
    )

    X_num = X[numeric_cols].copy() if numeric_cols else None

    selection_methods = fe.selection_methods or {}
    extraction_methods = fe.extraction_methods or {}

    logger.debug(
        "Feature selection ve extraction ayarları okundu. selection_methods=%s, extraction_methods=%s",
        selection_methods,
        extraction_methods,
    )

    # 3.a Variance Threshold
    if X_num is not None and "variance_threshold" in selection_methods:
        thr = selection_methods["variance_threshold"].get("threshold", 0.0)
        try:
            thr = float(thr)
        except ValueError:
            logger.warning(
                "Variance threshold değeri float'a çevrilemedi, 0.0 kullanılacak. threshold=%s",
                thr,
            )
            thr = 0.0

        if thr > 0.0:
            self.send_progress(project_id, 40, "Variance threshold uygulanıyor...", step="feature_engineering")
            logger.info(
                "VarianceThreshold uygulanıyor. threshold=%s, başlangıç_sütun_sayısı=%s",
                thr,
                len(X_num.columns),
            )
            vt = VarianceThreshold(threshold=thr)
            try:
                X_num_array = vt.fit_transform(X_num)
                kept_mask = vt.get_support()
                kept_cols = [c for c, keep in zip(X_num.columns, kept_mask) if keep]
                X_num = pd.DataFrame(X_num_array, columns=kept_cols, index=X.index)
                numeric_cols = kept_cols
                logger.info(
                    "VarianceThreshold sonrası sütunlar güncellendi. Kalan sütun sayısı: %s, sütunlar: %s",
                    len(kept_cols),
                    kept_cols,
                )
            except Exception:
                logger.exception(
                    "VarianceThreshold uygulanırken hata oluştu, tüm sayısal kolonlarla devam edilecek."
                )
                # Hata olursa numeric kolonların tamamıyla devam edelim
                pass

    # 3.b PCA (numeric üzerinde)
    X_final = None
    final_feature_names = []

    if X_num is not None and "pca" in extraction_methods and numeric_cols:
        n_components = extraction_methods["pca"].get("n_components") or None
        try:
            if n_components is not None:
                n_components = int(n_components)
        except ValueError:
            logger.warning(
                "PCA bileşen sayısı integer'a çevrilemedi, otomatik bileşen sayısı belirlenecek. n_components=%s",
                n_components,
            )
            n_components = None

        max_components = max(1, min(len(numeric_cols), X_num.shape[0]))
        if not n_components or n_components > max_components:
            n_components = min(10, max_components)

        logger.info(
            "PCA uygulanacak. İzin verilen en fazla bileşen sayısı: %s, kullanılacak bileşen sayısı: %s",
            max_components,
            n_components,
        )

        self.send_progress(project_id, 60, f"PCA uygulanıyor (bileşen sayısı: {n_components})...", step="feature_engineering")

        try:
            pca = PCA(n_components=n_components)
            X_pca = pca.fit_transform(X_num)
            pca_cols = [f"pca_{i+1}" for i in range(n_components)]
            X_final = pd.DataFrame(X_pca, columns=pca_cols, index=X.index)
            final_feature_names.extend(pca_cols)
            logger.info(
                "PCA başarıyla uygulandı. Yeni feature sayısı: %s, feature isimleri: %s",
                len(pca_cols),
                pca_cols,
            )
        except Exception:
            logger.exception(
                "PCA uygulanırken hata oluştu, orijinal sayısal kolonlarla devam edilecek."
            )
            # PCA patlarsa eski numeric kolonlarla devam edelim
            X_final = X_num.copy()
            final_feature_names.extend(list(X_final.columns))
    else:
        # PCA seçilmediyse, varsa numeric kolonları direkt kullan
        if X_num is not None:
            X_final = X_num.copy()
            final_feature_names.extend(list(X_final.columns))
            logger.info(
                "PCA seçilmedi veya koşullar sağlanmadı. Doğrudan sayısal kolonlar kullanılacak. Sütunlar: %s",
                final_feature_names,
            )

    if X_final is None:
        # Hiç feature yoksa, model eğitimi anlamsız – ama akışı bozmamak için sadece label'lı data döndürelim
        logger.warning(
            "Hiç feature elde edilemedi, sadece etiket sütunu kullanılacak. (label_col=%s)",
            label_col,
        )
        self.send_progress(project_id, 80, "Sayısal özellik bulunamadı, sadece etiket sütunu kullanılacak.", step="feature_engineering")
        processed_df = df[[label_col]].copy()
        final_feature_names = []
    else:
        self.send_progress(project_id, 80, "İşlenmiş veri seti oluşturuluyor...", step="feature_engineering")
        processed_df = pd.concat([X_final, y], axis=1)
        logger.info(
            "İşlenmiş veri seti oluşturuldu. Satır sayısı: %s, Sütun sayısı: %s",
            processed_df.shape[0],
            processed_df.shape[1],
        )
    
    # 4) Opsiyonel sınıf dengesizliği (imbalance) düzeltme
    method = getattr(fe, "imbalance_method", "NONE")
    target_ratio = getattr(fe, "imbalance_target_ratio", None)
    random_state = getattr(fe, "imbalance_random_state", None) or 42

    if method and method != "NONE":
        self.send_progress(
            project_id,
            90,
            "Sınıf dengesizliği için örnekleme uygulanıyor...",
            step="feature_engineering",
        )
        try:
            processed_df = _apply_imbalance_sampling(
                processed_df,
                label_col=label_col,
                method=method,
                target_ratio=target_ratio,
                random_state=random_state,
                logger=logger,
            )
        except Exception:
            logger.exception(
                "Imbalance örnekleme uygulanırken hata oluştu, orijinal işlenmiş veri seti kullanılacak."
            )

    # 5) CSV olarak kaydet
    csv_bytes = processed_df.to_csv(index=False).encode("utf-8")
    filename = f"{project.slug}_{fe.dataset_version.id}_features.csv"
    logger.debug(
        "İşlenmiş veri seti CSV olarak kaydedilecek. filename=%s, byte_uzunluğu=%s",
        filename,
        len(csv_bytes),
    )

    fe.processed_file.save(filename, ContentFile(csv_bytes), save=False)
    fe.selected_features = final_feature_names
    fe.is_applied = True
    fe.applied_at = timezone.now()
    fe.save()

    # === Feature Engineering Summary Oluştur ===
    # Genel sayılar
    row_count = processed_df.shape[0]
    column_count = processed_df.shape[1]
    missing_cells = int(processed_df.isna().sum().sum())

    # Önizleme (ilk 5 satır)
    preview_columns = list(processed_df.columns)
    preview_sample = processed_df.head(5).to_dict(orient="records")

    # Etiket dağılımı (varsa)
    if label_col in processed_df.columns:
        class_counts = processed_df[label_col].value_counts().to_dict()
        # JSON uyumu için string anahtar
        class_counts = {str(k): int(v) for k, v in class_counts.items()}
    else:
        class_counts = {}

    FeatureEngineeringSummary.objects.update_or_create(
        dataset_version=fe.dataset_version,
        defaults={
            "row_count": row_count,
            "column_count": column_count,
            "missing_cells": missing_cells,
            "preview_columns": preview_columns,
            "preview_sample": preview_sample,
            "class_balance": class_counts
        }
    )
    
    logger.info(
        "FeatureEngineeringConfig güncellendi ve işlenmiş dosya kaydedildi. (fe_id=%s, selected_feature_sayısı=%s)",
        fe.id,
        len(final_feature_names),
    )

    self.send_progress(project_id, 100, "Özellik mühendisliği tamamlandı.", step="feature_engineering")
    logger.info("run_feature_engineering_task başarıyla tamamlandı. (feature_config_id=%s)", feature_config_id)

def _compute_class_balance(df: pd.DataFrame, label_col: str) -> dict:
    counts = df[label_col].value_counts(dropna=True)
    result = {}
    for k, v in counts.items():
        try:
            key = str(int(k))
        except (ValueError, TypeError):
            key = str(k)
        result[key] = int(v)
    # 0/1 yoksa da anahtar olarak bulunsun
    for key in ("0", "1"):
        result.setdefault(key, 0)
    return result

@shared_task(bind=True, base=ProgressTask)
def run_split_task(self, split_config_id: int):
    """
    SplitConfig'e göre train/test oranını ve stratejiyi kullanarak
    gerçek bir Holdout split uygular ve train/test CSV dosyalarını üretir.

    - Mümkünse FeatureEngineeringConfig.processed_file'i baz alır
    - Yoksa orijinal CSV + label mapping ile çalışır
    - Sadece HOLDOUT için train/test CSV oluşturur
    - CROSS_VALIDATION / RESUB için şimdilik sadece config'i kaydeder, asıl CV splitleri
      model eğitim task'lerinde yapılacak.
    """
    logger.info("run_split_task başladı (split_config_id=%s)", split_config_id)

    try:
        split = SplitConfig.objects.select_related(
            "dataset_version",
            "dataset_version__dataset",
            "dataset_version__dataset__project",
        ).get(id=split_config_id)
        logger.debug(
            "SplitConfig bulundu (id=%s, dataset_version_id=%s, project_id=%s)",
            split.id,
            split.dataset_version_id,
            split.dataset_version.dataset.project_id,
        )
    except SplitConfig.DoesNotExist:
        logger.warning(
            "SplitConfig bulunamadı, split task'i sonlandırılıyor. (id=%s)",
            split_config_id,
        )
        return

    dataset_version = split.dataset_version
    dataset = dataset_version.dataset
    project = dataset.project
    project_id = project.id

    self.send_progress(project_id, 10, "Train/Test split işlemi başlatılıyor...", step="split")
    logger.info(
        "Train/Test split işlemi başlatıldı. (project_id=%s, dataset_id=%s, dataset_version_id=%s)",
        project_id,
        dataset.id,
        dataset_version.id,
    )

    # LabelConfig gerekli
    try:
        label_config = dataset_version.label_config
        logger.debug(
            "Split için LabelConfig bulundu. (id=%s, dataset_version_id=%s)",
            label_config.id,
            label_config.dataset_version_id,
        )
    except LabelConfig.DoesNotExist:
        logger.error(
            "Split için LabelConfig bulunamadı. (dataset_version_id=%s)",
            dataset_version.id,
        )
        self.send_progress(project_id, 100, "Split için etiket yapılandırması bulunamadı.", step="split")
        return

    # Baz alınacak CSV:
    # 1) Özellik mühendisliği çıktı CSV'si varsa onu kullan
    # 2) Yoksa orijinal CSV'yi + label mapping uygula
    base_df = None

    try:
        fe = dataset_version.feature_config
        logger.debug(
            "Split için FeatureEngineeringConfig bulundu. (id=%s, is_applied=%s)",
            fe.id,
            fe.is_applied,
        )
    except FeatureEngineeringConfig.DoesNotExist:
        fe = None
        logger.info("Split için FeatureEngineeringConfig bulunamadı, orijinal CSV kullanılabilir.")

    if fe and fe.is_applied and fe.processed_file:
        try:
            base_df = pd.read_csv(fe.processed_file.path)
            logger.info(
                "Split için FeatureEngineeringConfig.processed_file kullanıldı. Satır sayısı: %s, Sütun sayısı: %s",
                base_df.shape[0],
                base_df.shape[1],
            )
        except Exception:
            logger.exception(
                "FeatureEngineeringConfig.processed_file okunurken hata oluştu, diğer kaynaklara düşülecek. (path=%s)",
                fe.processed_file.path,
            )
            base_df = None
    
    if base_df is None:
        # Önce preprocessing CSV'ye bak
        try:
            preprocessing_config = dataset_version.preprocessing_config
        except PreprocessingConfig.DoesNotExist:
            preprocessing_config = None

        if preprocessing_config and preprocessing_config.is_applied and preprocessing_config.processed_file:
            try:
                base_df = pd.read_csv(preprocessing_config.processed_file.path)
                logger.info(
                    "Split için PreprocessingConfig.processed_file kullanıldı. Satır sayısı: %s, Sütun sayısı: %s",
                    base_df.shape[0],
                    base_df.shape[1],
                )
            except Exception:
                logger.exception(
                    "PreprocessingConfig.processed_file okunurken hata oluştu, ColumnSelection'a geçilecek. (path=%s)",
                    preprocessing_config.processed_file.path,
                )
                base_df = None

    # Eğer feature engineering CSV yoksa, önce sütun konfigürasyonundaki CSV'ye bak
    if base_df is None:
        # Sütun konfigürasyonundaki CSV'ye bak
        try:
            column_config = dataset_version.column_config
        except ColumnSelectionConfig.DoesNotExist:
            column_config = None

        if column_config and column_config.is_applied and column_config.processed_file:
            try:
                base_df = pd.read_csv(column_config.processed_file.path)
                logger.info(
                    "Split için ColumnSelectionConfig.processed_file kullanıldı. Satır sayısı: %s, Sütun sayısı: %s",
                    base_df.shape[0],
                    base_df.shape[1],
                )
            except Exception:
                logger.exception(
                    "ColumnSelectionConfig.processed_file okunurken hata oluştu, orijinal CSV'ye düşülecek. (path=%s)",
                    column_config.processed_file.path,
                )
                base_df = None

    if base_df is None:
        # Orijinal CSV'ye dön ve label mapping uygula
        if not dataset.original_file:
            logger.error(
                "Split için orijinal CSV dosyası bulunamadı. (dataset_id=%s)",
                dataset.id,
            )
            self.send_progress(project_id, 100, "Split için CSV dosyası bulunamadı.", step="split")
            return

        try:
            df = pd.read_csv(dataset.original_file.path)
            logger.info(
                "Split için orijinal CSV okundu. Satır sayısı: %s, Sütun sayısı: %s",
                df.shape[0],
                df.shape[1],
            )
        except Exception:
            logger.exception(
                "Split için CSV dosyası okunurken hata oluştu. (path=%s)",
                dataset.original_file.path,
            )
            self.send_progress(project_id, 100, "CSV dosyası okunurken hata oluştu.", step="split")
            return

        label_col = label_config.label_column
        if label_col not in df.columns:
            logger.error(
                "Split için etiket sütunu CSV'de bulunamadı. label_column=%s, mevcut_sütunlar=%s",
                label_col,
                list(df.columns),
            )
            self.send_progress(project_id, 100, "Etiket sütunu CSV'de bulunamadı.", step="split")
            return

        logger.debug("Split için etiket sütunu bulundu: %s", label_col)

        series = df[label_col].astype(str).str.strip()
        positive_set = set(label_config.positive_values)
        negative_set = set(label_config.negative_values)
        logger.info(
            "Split için label mapping setleri hazırlandı. positive_values=%s, negative_values=%s",
            positive_set,
            negative_set,
        )

        mapped = []
        for v in series:
            if v in positive_set:
                mapped.append(1)
            elif v in negative_set:
                mapped.append(0)
            else:
                mapped.append(None)

        df[label_col] = mapped
        before_drop = df.shape[0]
        df = df.dropna(subset=[label_col])
        after_drop = df.shape[0]
        logger.info(
            "Split için None label satırları düşürüldü. Önce: %s, Sonra: %s, Düşen satır sayısı: %s",
            before_drop,
            after_drop,
            before_drop - after_drop,
        )
        base_df = df

    label_col = label_config.label_column
    logger.debug("Split işlemi label_col=%s ile devam ediyor.", label_col)

    # Eğer CROSS_VALIDATION veya RESUB ise sadece config'i kaydedip CSV üretmiyoruz
    if split.strategy != SplitConfig.STRATEGY_HOLDOUT:
        logger.info(
            "Split stratejisi HOLDOUT olmadığı için (strategy=%s) sadece strateji bilgisi kaydedilecek.",
            split.strategy,
        )
        self.send_progress(
            project_id,
            100,
            "Cross-Validation/Resub stratejisi kaydedildi. Split işlemi model eğitim aşamasında uygulanacak.",
            step="split",
        )
        return

    # HOLDOUT split
    self.send_progress(project_id, 40, "Holdout split uygulanıyor...", step="split")
    logger.info(
        "HOLDOUT split uygulanıyor. test_size=%s, shuffle=%s, stratify=%s, random_state=%s",
        split.test_size,
        split.shuffle,
        split.stratify,
        split.random_state,
    )

    stratify_vec = base_df[label_col] if split.stratify else None

    try:
        train_df, test_df = train_test_split(
            base_df,
            test_size=split.test_size,
            shuffle=split.shuffle,
            stratify=stratify_vec,
            random_state=split.random_state,
        )
        train_balance = _compute_class_balance(train_df, label_col)
        test_balance = _compute_class_balance(test_df, label_col)
        logger.info(
            "Train/Test split başarıyla uygulandı. train_shape=%s, test_shape=%s",
            train_df.shape,
            test_df.shape,
        )
    except Exception:
        logger.exception("Train/Test split sırasında hata oluştu.")
        self.send_progress(project_id, 100, "Train/Test split sırasında hata oluştu.", step="split")
        return

    # CSV'leri kaydet
    self.send_progress(project_id, 80, "Train/Test CSV dosyaları oluşturuluyor...", step="split")

    train_bytes = train_df.to_csv(index=False).encode("utf-8")
    test_bytes = test_df.to_csv(index=False).encode("utf-8")

    train_name = f"{project.slug}_{dataset_version.id}_train.csv"
    test_name = f"{project.slug}_{dataset_version.id}_test.csv"

    logger.debug(
        "Train/Test CSV'leri kaydedilecek. train_name=%s, test_name=%s, train_bytes=%s, test_bytes=%s",
        train_name,
        test_name,
        len(train_bytes),
        len(test_bytes),
    )

    split.train_class_balance = train_balance
    split.test_class_balance = test_balance

    split.train_file.save(train_name, ContentFile(train_bytes), save=False)
    split.test_file.save(test_name, ContentFile(test_bytes), save=False)
    split.save()
    logger.info(
        "SplitConfig güncellendi ve Train/Test dosyaları kaydedildi. (split_id=%s)",
        split.id,
    )

    self.send_progress(project_id, 100, "Train/Test split tamamlandı.", step="split")
    logger.info("run_split_task başarıyla tamamlandı. (split_config_id=%s)", split_config_id)

@shared_task(bind=True, base=ProgressTask)
def run_preprocessing_task(self, preprocessing_config_id: int):
    """
    PreprocessingConfig'e göre metinsel sütunları vektöre çevirir.
    Kaynak CSV:
      1) ColumnSelectionConfig.processed_file (varsa)
      2) Orijinal CSV

    Çıktıyı PreprocessingConfig.processed_file içine yazar,
    ColumnSelectionConfig.included_columns listesini günceller
    ve build_dataset_summary ile özetleri günceller.
    """
    logger.info("run_preprocessing_task başladı (preprocessing_config_id=%s)", preprocessing_config_id)

    try:
        pre = PreprocessingConfig.objects.select_related(
            "dataset_version",
            "dataset_version__dataset",
            "dataset_version__dataset__project",
        ).get(id=preprocessing_config_id)
        logger.debug(
            "PreprocessingConfig bulundu (id=%s, dataset_version_id=%s, project_id=%s)",
            pre.id,
            pre.dataset_version_id,
            pre.dataset_version.dataset.project_id,
        )
    except PreprocessingConfig.DoesNotExist:
        logger.warning(
            "PreprocessingConfig bulunamadı, preprocessing task sonlandırılıyor. (id=%s)",
            preprocessing_config_id,
        )
        return

    dataset = pre.dataset_version.dataset
    project = dataset.project
    project_id = project.id

    self.send_progress(project_id, 5, "Metinsel sütunlar için vektörleştirme başlatılıyor...", step="preprocessing")

    # Label kolonu varsa, onu dokunmadan bırakmak için öğrenelim
    try:
        label_config = pre.dataset_version.label_config
        label_col = label_config.label_column if label_config.is_applied else None
    except LabelConfig.DoesNotExist:
        label_config = None
        label_col = None

    # Kaynak CSV: önce column_config, sonra orijinal
    file_field = None
    try:
        column_config = pre.dataset_version.column_config
    except ColumnSelectionConfig.DoesNotExist:
        column_config = None

    # 1) Daha önce preprocessing yapılmışsa → ONUN CSV’sinden devam et
    try:
        prev_pre = pre.dataset_version.preprocessing_config
    except PreprocessingConfig.DoesNotExist:
        prev_pre = None

    if prev_pre and prev_pre.is_applied and prev_pre.processed_file:
        file_field = prev_pre.processed_file
        logger.info("Preprocessing giriş dosyası: önceki preprocessing CSV kullanılıyor: %s", file_field.path)

    # 2) Preprocessing yok ama ColumnSelection uygulanmışsa → onu kullan
    elif column_config and column_config.is_applied and column_config.processed_file:
        file_field = column_config.processed_file
        logger.info("Preprocessing giriş dosyası: column_config CSV kullanılıyor: %s", file_field.path)

    # 3) Hiçbiri yoksa → orijinal CSV
    else:
        file_field = dataset.original_file
        logger.info("Preprocessing giriş dosyası: orijinal CSV kullanılıyor: %s", file_field.path)

    if not file_field:
        logger.error(
            "Preprocessing için kullanılabilir CSV dosyası bulunamadı. (dataset_id=%s)",
            dataset.id,
        )
        self.send_progress(project_id, 100, "Preprocessing için CSV dosyası bulunamadı.", step="preprocessing")
        return

    try:
        df = pd.read_csv(file_field.path)
        logger.info(
            "Preprocessing için CSV okundu. Satır=%s, Sütun=%s",
            df.shape[0],
            df.shape[1],
        )
    except Exception:
        logger.exception("Preprocessing sırasında CSV okunurken hata oluştu. (path=%s)", file_field.path)
        self.send_progress(project_id, 100, "CSV dosyası okunurken hata oluştu.", step="preprocessing")
        return

    # Vektörleştirilecek sütunlar
    text_cols_conf = pre.text_columns or []
    # Label sütununu text encoding’e sokmayalım
    text_cols = [
        c for c in text_cols_conf
        if c in df.columns and (not label_col or c != label_col)
    ]

    encoder_type = pre.encoder_type

    if not text_cols or encoder_type == PreprocessingConfig.ENCODER_NONE:
        logger.info(
            "Preprocessing için vektörleştirilecek metinsel sütun yok veya encoder tipi NONE. text_cols=%s, encoder=%s",
            text_cols,
            encoder_type,
        )
        processed_df = df
    else:
        # Çalışılacak dataframe kopyası
        processed_df = df.copy()

        if encoder_type == PreprocessingConfig.ENCODER_ONE_HOT:
            self.send_progress(
                project_id,
                40,
                "Metinsel sütunlar One-Hot ile vektöre çevriliyor...",
                step="preprocessing",
            )
            logger.info(
                "Metinsel sütunlar One-Hot ile vektöre çevriliyor. text_cols=%s",
                text_cols,
            )

            for col in text_cols:
                series = processed_df[col].astype(str).str.strip()
                # dtype=int vererek 0/1 numeric çıktılar elde ediyoruz
                dummies = pd.get_dummies(series, prefix=col, dtype=int)
                processed_df = pd.concat(
                    [processed_df.drop(columns=[col]), dummies],
                    axis=1,
                )

            logger.info(
                "One-Hot preprocessing sonrası veri seti: Satır=%s, Sütun=%s",
                processed_df.shape[0],
                processed_df.shape[1],
            )

        elif encoder_type == PreprocessingConfig.ENCODER_HYBRID:
            self.send_progress(
                project_id,
                40,
                "Metinsel sütunlar Hybrid (Label + Frequency) ile vektöre çevriliyor...",
                step="preprocessing",
            )
            logger.info(
                "Metinsel sütunlar Hybrid (Label + Frequency) ile vektöre çevriliyor. text_cols=%s",
                text_cols,
            )

            for col in text_cols:
                series = processed_df[col].astype(str).str.strip()

                # Label Encoding: her kategoriye bir integer kod
                codes, uniques = pd.factorize(series, sort=True)
                label_col_name = f"{col}_label"
                processed_df[label_col_name] = codes.astype("int64")

                # Frequency Encoding: her kategorinin oranı
                value_counts = series.value_counts(normalize=True)
                freq_series = series.map(value_counts)
                freq_col_name = f"{col}_freq"
                processed_df[freq_col_name] = freq_series.astype(float)

                # Orijinal text sütunu artık gereksiz
                processed_df = processed_df.drop(columns=[col])

            logger.info(
                "Hybrid preprocessing sonrası veri seti: Satır=%s, Sütun=%s",
                processed_df.shape[0],
                processed_df.shape[1],
            )
        else:
            # Güvenlik: bilinmeyen encoder tipi olursa dokunmuyoruz
            logger.warning(
                "Bilinmeyen encoder tipi, preprocessing sırasında encoding atlandı. encoder_type=%s",
                encoder_type,
            )
            processed_df = df

    self.send_progress(project_id, 80, "Vektörleştirilmiş CSV oluşturuluyor...", step="preprocessing")
    if label_col and label_col in processed_df.columns:
        # Label'ı ayır
        y = processed_df[label_col]
        X = processed_df.drop(columns=[label_col])

        # Yeni sıralama: X kolonu + en sonda y
        processed_df = pd.concat([X, y], axis=1)
    csv_bytes = processed_df.to_csv(index=False).encode("utf-8")
    filename = f"{project.slug}_{pre.dataset_version.id}_preprocessed.csv"

    pre.processed_file.save(filename, ContentFile(csv_bytes), save=False)
    pre.is_applied = True
    pre.applied_at = timezone.now()
    pre.save()

    logger.info(
        "PreprocessingConfig güncellendi ve vektörleştirilmiş CSV kaydedildi. (pre_id=%s, file=%s)",
        pre.id,
        pre.processed_file.name,
    )

    # ColumnSelectionConfig.included_columns listesini de güncelle:
    # Amaç: One-Hot/Hybrid sonrası üretilen tüm sütunlar
    # Sütun Seçimi panelinde "seçili" gibi gelsin.
    column_config, _ = ColumnSelectionConfig.objects.get_or_create(
        dataset_version=pre.dataset_version
    )
    column_config.included_columns = list(processed_df.columns)
    # categorical_mappings ve processed_file'a dokunmuyoruz
    column_config.save(update_fields=["included_columns"])

    logger.info(
        "ColumnSelectionConfig.included_columns güncellendi. (dataset_version_id=%s, column_count=%s)",
        pre.dataset_version_id,
        len(column_config.included_columns),
    )

    # Özetleri yeni CSV üzerinden güncelle
    build_dataset_summary(dataset)

    self.send_progress(project_id, 100, "Metinsel sütunların vektörleştirilmesi tamamlandı.", step="preprocessing")
    logger.info("run_preprocessing_task başarıyla tamamlandı. (preprocessing_config_id=%s)", preprocessing_config_id)