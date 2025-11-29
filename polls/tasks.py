from celery import shared_task
import logging
import joblib
import pandas as pd
from django.shortcuts import get_object_or_404
from ml_experiments.models import ModelRun
logger = logging.getLogger(__name__)
from .models import PollConfig, FieldType, PollResponse

@shared_task()
def apply_model_prediction(poll_id, response_id) -> None:
    """
    PollConfig üzerinde seçili olan model_run'dan modeli yükler,
    anket cevaplarını tek satırlık bir DataFrame'e çevirip
    predict / predict_proba çalıştırır ve sonucu PollResponse'a yazar.
    """
    poll = get_object_or_404(PollConfig, id=poll_id)
    response = get_object_or_404(PollResponse, id=response_id)
    model_run = getattr(poll, "model_run", None)
    if not model_run:
        logger.warning("PollConfig için model_run tanımlı değil. Tahmin yapılmadı. (poll_id=%s)", poll.id)
        return

    artifacts = getattr(model_run, "artifacts", None)
    if not artifacts or not artifacts.model_file:
        logger.warning(
            "ModelRun için artifacts veya model_file bulunamadı. Tahmin yapılmadı. (run_id=%s)", 
            model_run.id
        )
        return

    # Modeli yükle
    try:
        model = joblib.load(artifacts.model_file.path)
    except Exception:
        logger.exception(
            "Model dosyası yüklenirken hata oluştu. (path=%s)", 
            artifacts.model_file.path
        )
        return

    # Cevapları kolon adına göre tek satırlık dict'e çevir
    row_data = {}
    questions = poll.questions.all().order_by("order", "id")

    for q in questions:
        ans = response.answers.filter(question=q).first()
        if not ans:
            row_data[q.column_name] = None
            continue

        # NUMBER / SELECT için numeric_value, TEXT için raw_value gönderiyoruz
        if q.field_type in (FieldType.NUMBER, FieldType.SELECT) and ans.numeric_value is not None:
            row_data[q.column_name] = ans.numeric_value
        else:
            row_data[q.column_name] = ans.raw_value

    # Tek satırlık DataFrame
    try:
        df = pd.DataFrame([row_data])
    except Exception:
        logger.exception("Anket cevaplarından DataFrame oluşturulurken hata oluştu.")
        return

    # Tahmin
    label = None
    proba = None

    try:
        # predict_proba varsa kullan
        if hasattr(model, "predict_proba"):
            proba_arr = model.predict_proba(df)
            # binary classification varsayalım → pozitif sınıf index 1
            if proba_arr.ndim == 2 and proba_arr.shape[1] >= 2:
                proba = float(proba_arr[0][1])
            else:
                # tek kolonlu ise direkt ilkini al
                proba = float(proba_arr[0][0])
    except Exception:
        logger.exception("Model predict_proba sırasında hata oluştu.")

    try:
        if hasattr(model, "predict"):
            label_arr = model.predict(df)
            if len(label_arr) > 0:
                label = label_arr[0]
    except Exception:
        logger.exception("Model predict sırasında hata oluştu.")

    # Sonuçları response'a yaz
    try:
        if label is not None:
            try:
                response.predicted_label = float(label)
            except (TypeError, ValueError):
                # label stringse bile en azından None bırakmayalım dersen,
                # burada string'i saklamak için modelini değiştirebilirsin.
                response.predicted_label = None

        if proba is not None:
            response.predicted_proba = float(proba)

        response.save(update_fields=["predicted_label", "predicted_proba"])
    except Exception:
        logger.exception("PollResponse tahmin sonuçları kaydedilirken hata oluştu.")
