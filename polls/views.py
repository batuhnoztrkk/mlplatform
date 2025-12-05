from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views import View
from django.db.models import Avg, Count, Min, Max
from projects.models import Project
from datasets.models import DatasetSummary, DatasetVersion
from ml_experiments.models import ModelRun
from django.urls import reverse
import json

from .models import PollConfig, PollQuestion, FieldType, NumberSubtype, PollResponse, PollAnswer
from .utils import get_client_ip, get_user_agent, has_already_answered, build_response_cookie, generate_qr_code
from .tasks import apply_model_prediction


class PollGenerateView(LoginRequiredMixin, View):
    """
    Proje sahibinin, yüklediği ham CSV'ye göre anket şablonu oluşturduğu sayfa.
    Sütunlar listelenir, her sütun için:
      - alan tipi (number/select/text/skip)
      - başlık / açıklama
      - numeric ise min/max/step + subtype
      - select ise label=value seçenekleri
    seçilebilir.

    Mevcut bir anket varsa EDIT modunda, yoksa CREATE modunda çalışır.
    """

    template_name = "projects/detail.html"

    def get_project_and_version(self, request, slug):
        project = get_object_or_404(Project, slug=slug, owner=request.user)
        dataset = getattr(project, "dataset", None)
        if not dataset:
            messages.error(request, "Bu proje için henüz bir veri seti yüklenmemiş.")
            return None, None, None

        dataset_version = dataset.versions.filter(is_active=True).first()
        if not dataset_version:
            messages.error(request, "Aktif bir veri seti versiyonu bulunamadı.")
            return None, None, None

        try:
            summary = dataset_version.summary
        except DatasetSummary.DoesNotExist:
            summary = None

        return project, dataset_version, summary

    def _build_question_entries(self, columns, poll):
        """
        CSV sütunlarını ve varsa mevcut PollQuestion kayıtlarını birleştirip
        template'in kullanacağı tek bir liste haline getirir.
        """
        existing_map = {}
        if poll:
            existing_map = {q.column_name: q for q in poll.questions.all()}

        entries = []

        for col in columns:
            q = existing_map.get(col)

            if q:
                # SELECT seçeneklerini textarea formatına çevir: "Etiket=Değer;Etiket2=Değer2"
                if q.options:
                    opt_chunks = []
                    for opt in q.options:
                        label = str(opt.get("label", "")).strip()
                        value = str(opt.get("value", "")).strip()
                        if label or value:
                            opt_chunks.append(f"{label}={value}")
                    options_raw = ";".join(opt_chunks)
                else:
                    options_raw = ""

                entries.append({
                    "column": col,
                    "type": q.field_type,                         # NUMBER / SELECT / TEXT
                    "title": q.title,
                    "description": q.description,
                    "number_subtype": q.number_subtype or NumberSubtype.INT,
                    "min": q.min_value if q.min_value is not None else "",
                    "max": q.max_value if q.max_value is not None else "",
                    "step": q.step if q.step is not None else "",
                    "options_raw": options_raw,
                    "is_existing": True,
                })
            else:
                # Bu sütun için daha önce soru tanımlanmamışsa default SKIP
                entries.append({
                    "column": col,
                    "type": "SKIP",
                    "title": col,
                    "description": "",
                    "number_subtype": NumberSubtype.INT,
                    "min": "",
                    "max": "",
                    "step": "",
                    "options_raw": "",
                    "is_existing": False,
                })

        return entries

    def get(self, request, slug, *args, **kwargs):
        project, dataset_version, summary = self.get_project_and_version(request, slug)
        if not project:
            return redirect("projects:detail", slug=slug)

        poll = getattr(project, "poll_config", None)
        columns = summary.preview_columns if summary else []

        question_entries = self._build_question_entries(columns, poll)

        # Algoritma seçimi için sadece başarılı ModelRun'ları gösterelim
        model_runs = (
            ModelRun.objects.filter(config__project=project, status="SUCCESS")
            .select_related("config", "dataset_version", "split_config")
            .order_by("config__algorithm", "config__name")
        )

        context = {
            "project": project,
            "dataset_version": dataset_version,
            "summary": summary,
            "poll": poll,
            "question_entries": question_entries,
            "model_runs": model_runs,
            "is_edit_mode": poll is not None,
            "url": "poll_generate",
        }
        return render(request, self.template_name, context)

    @transaction.atomic
    def post(self, request, slug, *args, **kwargs):
        project, dataset_version, summary = self.get_project_and_version(request, slug)
        if not project:
            return redirect("projects:detail", slug=slug)

        # Hangi model run kullanılacak?
        run_id = request.POST.get("model_run_id")
        model_run = get_object_or_404(ModelRun, id=run_id, config__project=project)

        title = request.POST.get("poll_title") or f"{project.name} Anketi"
        description = request.POST.get("poll_description") or ""

        # Mevcut poll varsa güncelle, yoksa oluştur (aynı kaydı kullanıyoruz = edit mode)
        poll, created = PollConfig.objects.update_or_create(
            project=project,
            defaults={
                "dataset_version": dataset_version,
                "model_run": model_run,
                "title": title,
                "description": description,
                "is_active": True,
                "public_slug": (getattr(project, "slug", "poll") + "_poll")[:32],
            },
        )

        # Eski soruları temizleyip baştan kuruyoruz (kullanıcıya fark etmez, edit gibi davranır)
        poll.questions.all().delete()

        total = int(request.POST.get("total_questions", 0))
        order = 0

        def to_float(val, default=None):
            try:
                return float(val)
            except (TypeError, ValueError):
                return default

        for i in range(total):
            col_name = request.POST.get(f"q{i}_name")
            field_type = request.POST.get(f"q{i}_type")

            if not col_name or not field_type or field_type == "SKIP":
                continue

            order += 1
            title_i = request.POST.get(f"q{i}_title") or col_name
            desc_i = request.POST.get(f"q{i}_desc") or ""

            q_kwargs = {
                "poll": poll,
                "column_name": col_name,
                "field_type": field_type,
                "title": title_i,
                "description": desc_i,
                "order": order,
            }

            if field_type == FieldType.NUMBER:
                subtype = request.POST.get(f"q{i}_number_subtype") or NumberSubtype.FLOAT
                min_raw = request.POST.get(f"q{i}_min") or ""
                max_raw = request.POST.get(f"q{i}_max") or ""
                step_raw = request.POST.get(f"q{i}_step") or ""

                q_kwargs["number_subtype"] = subtype
                q_kwargs["min_value"] = to_float(min_raw, None)
                q_kwargs["max_value"] = to_float(max_raw, None)
                q_kwargs["step"] = to_float(
                    step_raw,
                    1.0 if subtype == NumberSubtype.INT else 0.01,
                )

            elif field_type == FieldType.SELECT:
                # "Evet=1;Hayır=0" formatında gelecek metni parse edelim
                raw_opts = request.POST.get(f"q{i}_options") or ""
                options = []
                for chunk in raw_opts.split(";"):
                    chunk = chunk.strip()
                    if not chunk:
                        continue
                    if "=" in chunk:
                        label, value = chunk.split("=", 1)
                    else:
                        label, value = chunk, chunk
                    options.append({"label": label.strip(), "value": value.strip()})
                q_kwargs["options"] = options

            # TEXT için ekstra bir şey yok

            PollQuestion.objects.create(**q_kwargs)
        
        # ----------------------------------------------------
        #  QR KOD OLUŞTURMA
        # ----------------------------------------------------
        public_url = request.build_absolute_uri(
            reverse("polls:public", kwargs={"slug": project.slug})
        )

        qr_file = generate_qr_code(public_url)

        poll.qr_code.save(
            f"poll_{project.slug}_qr.png",
            qr_file,
            save=True
        )

        messages.success(
            request,
            "Anket ayarları kaydedildi." if created else "Anket ayarları güncellendi."
        )

        # Kaydedince public anket sayfasına yönlendiriyoruz
        return redirect("polls:public", slug=project.slug)

import logging

from ml_experiments.models import ModelRun
logger = logging.getLogger(__name__)

class PollPublicView(View):
    """
    Herkesin erişebildiği anket doldurma sayfası.
    Aynı kullanıcıyı tekrar sokmamak için IP / UA / cookie kontrolü yapıyoruz.
    """

    template_name = "polls/poll_form.html"

    def get_poll(self, slug):
        project = get_object_or_404(Project, slug=slug)
        poll = getattr(project, "poll_config", None)
        if not poll or not poll.is_active:
            return project, None
        return project, poll

    def get(self, request, slug, *args, **kwargs):
        project, poll = self.get_poll(slug)
        if not poll:
            messages.error(request, "Bu proje için aktif bir anket bulunamadı.")
            return redirect("projects:detail", slug=project.slug)

        if has_already_answered(request, poll):
            messages.info(request, "Bu ankete daha önce katılmışsınız. Sonuç sayfasına yönlendirildiniz.")
            return redirect("polls:result", slug=project.slug)

        questions = poll.questions.all()
        context = {
            "project": project,
            "poll": poll,
            "questions": questions,
        }
        return render(request, self.template_name, context)

    def post(self, request, slug, *args, **kwargs):
        project, poll = self.get_poll(slug)
        if not poll:
            messages.error(request, "Bu proje için aktif bir anket bulunamadı.")
            return redirect("projects:detail", slug=slug)

        if has_already_answered(request, poll):
            messages.info(request, "Bu ankete daha önce katılmışsınız.")
            return redirect("polls:result", slug=project.slug)

        questions = list(poll.questions.all())

        response = PollResponse(
            poll=poll,
            client_ip=get_client_ip(request),
            user_agent=get_user_agent(request),
        )
        response.save()

        for q in questions:
            key = f"q{q.id}"
            raw = request.POST.get(key, "").strip()
            if not raw and q.is_required:
                # basit validasyon; gerçek hayatta form hatası gösterilebilir
                continue

            numeric_val = None
            if q.field_type == FieldType.NUMBER:
                try:
                    numeric_val = float(raw)
                except (TypeError, ValueError):
                    numeric_val = None
            elif q.field_type == FieldType.SELECT:
                try:
                    numeric_val = float(raw)
                except (TypeError, ValueError):
                    numeric_val = None

            PollAnswer.objects.create(
                response=response,
                question=q,
                raw_value=raw,
                numeric_value=numeric_val,
            )

        # 🔹 BURADA MODELİ ÇALIŞTIRIP TAHMİNİ RESPONSE'A YAZIYORUZ
        apply_model_prediction.delay(poll.id, response.id)

        # Cookie set et
        from django.http import HttpResponseRedirect

        redirect_url = redirect("polls:result", slug=project.slug).url
        http_resp = HttpResponseRedirect(redirect_url)
        cookie_existing = request.COOKIES.get(f"poll_{poll.public_slug}")
        cookie_id = build_response_cookie(http_resp, poll, cookie_existing)
        response.cookie_id = cookie_id
        response.save(update_fields=["cookie_id"])

        return http_resp


class PollResultView(View):
    """
    Anket sonuçlarının özetlendiği herkese açık sayfa.

    Gösterilenler:
      - Genel özet:
        * Toplam yanıt sayısı
        * Model tahmini olan yanıt sayısı
        * Predicted label dağılımı (0/1) – pie chart için
        * Predicted proba scatter plot datası
        * Predicted proba ortalaması (%)
      - Soru bazlı istatistikler:
        * NUMBER: ortalama / min / max / count
        * SELECT: seçeneklerin sayısı ve yüzdesi
        * TEXT: son birkaç cevap
    """

    template_name = "polls/poll_result.html"

    def get(self, request, slug, *args, **kwargs):
        project = get_object_or_404(Project, slug=slug)
        poll = getattr(project, "poll_config", None)
        if not poll:
            messages.error(request, "Bu proje için aktif bir anket bulunamadı.")
            return redirect("projects:detail", slug=slug)

        questions = list(poll.questions.all())
        responses_qs = poll.responses.all()
        total_responses = responses_qs.count()

        # -----------------------------
        # 1) MODEL TAHMİN ÖZETİ + CHART DATA
        # -----------------------------
        pred_qs = responses_qs.filter(
            predicted_label__isnull=False,
            predicted_proba__isnull=False,
        )
        pred_count = pred_qs.count()

        prediction_summary = {
            "has_predictions": False,
            "count": 0,
            "positive_count": 0,
            "negative_count": 0,
            "avg_proba": None,
            "avg_proba_pct": 0.0,
        }

        # Chart dataları için default boş JSON
        pie_data_json = json.dumps({"labels": [], "values": []})
        scatter_points_json = json.dumps([])

        if pred_count > 0:
            # predicted_label değerlerini 0/1 kabul edip 0.5 threshold uygulayalım
            positive_count = pred_qs.filter(predicted_label__gte=0.5).count()
            negative_count = pred_count - positive_count

            avg_proba = pred_qs.aggregate(avg=Avg("predicted_proba"))["avg"]
            avg_proba_safe = avg_proba or 0.0

            prediction_summary = {
                "has_predictions": True,
                "count": pred_count,
                "positive_count": positive_count,
                "negative_count": negative_count,
                "avg_proba": avg_proba,
                "avg_proba_pct": avg_proba_safe * 100.0,
            }

            # Pie chart için sınıf dağılımı
            pie_data = {
                "labels": ["Negatif (0)", "Pozitif (1)"],
                "values": [negative_count, positive_count],
            }
            pie_data_json = json.dumps(pie_data)

            # Scatter plot için: yanıt sırası (1..N) vs predicted_proba
            scatter_points = []
            for idx, resp in enumerate(pred_qs.order_by("id")):
                if resp.predicted_proba is None:
                    continue
                scatter_points.append(
                    {
                        "x": idx + 1,               # yanıt sırası
                        "y": float(resp.predicted_proba),  # olasılık
                    }
                )
            scatter_points_json = json.dumps(scatter_points)

        # -----------------------------
        # 2) SORU BAZLI İSTATİSTİKLER
        # -----------------------------
        question_stats = []

        for q in questions:
            q_data = {
                "question": q,
                "type": q.field_type,
            }

            if q.field_type == FieldType.NUMBER:
                agg = (
                    PollAnswer.objects.filter(question=q, numeric_value__isnull=False)
                    .aggregate(
                        avg=Avg("numeric_value"),
                        count=Count("id"),
                        min=Min("numeric_value"),
                        max=Max("numeric_value"),
                    )
                )
                q_data["avg"] = agg["avg"]
                q_data["count"] = agg["count"]
                q_data["min"] = agg["min"]
                q_data["max"] = agg["max"]

            elif q.field_type == FieldType.SELECT:
                answers_qs = PollAnswer.objects.filter(question=q)
                opt_counts = (
                    answers_qs.values("raw_value")
                    .annotate(count=Count("id"))
                    .order_by("-count")
                )
                total = sum(row["count"] for row in opt_counts) or 1

                options = []
                for row in opt_counts:
                    percent = (row["count"] / total) * 100.0
                    options.append(
                        {
                            "raw_value": row["raw_value"],
                            "count": row["count"],
                            "percent": percent,
                        }
                    )

                q_data["options"] = options
                q_data["total"] = total

            else:  # TEXT
                last_answers = (
                    PollAnswer.objects.filter(question=q)
                    .order_by("-id")[:5]
                )
                q_data["last_answers"] = last_answers

            question_stats.append(q_data)

        context = {
            "project": project,
            "poll": poll,
            "total_responses": total_responses,
            "question_stats": question_stats,
            "prediction_summary": prediction_summary,
            "pie_data_json": pie_data_json,
            "scatter_points_json": scatter_points_json,
        }
        return render(request, self.template_name, context)