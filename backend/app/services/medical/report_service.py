"""Medical PDF/image report vault, biomarker extraction, and plain-language AI explainer."""

import io
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiofiles
from fastapi import HTTPException, UploadFile, status
from pypdf import PdfReader

from backend.app.config import get_settings
from backend.app.models.medical.medical_report import BiomarkerItem, MedicalReport
from backend.app.models.user import User
from backend.app.schemas.medical import BiomarkerOut, MedicalReportOut, ReportReviewRequest
from backend.app.services.agent.model_router import ModelRouter
from backend.app.services.medical.anatomy_localization import extract_cancer_localization, localization_to_out
from backend.app.services.medical.care_circle_service import CareCircleService
from backend.app.utils import ensure_utc, parse_object_id, utc_now
from backend.app.websocket.events import WSEventType
from backend.app.websocket.manager import ws_manager

ALLOWED_REPORT_MIMES = {
    "application/pdf",
    "text/plain",
    "text/csv",
    "text/markdown",
    "image/jpeg",
    "image/png",
    "image/webp",
}

# Deterministic biomarker patterns & adult oncology screening reference bands
BIOMARKER_RULES = [
    ("WBC", r"\b(?:wbc|white blood cell(?:s)?)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "x10^9/L", "4.0 - 11.0", 4.0, 11.0, 1.5),
    ("ANC", r"\b(?:anc|absolute neutrophil(?:s)?)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "x10^9/L", "1.5 - 8.0", 1.5, 8.0, 0.5),
    ("Hemoglobin", r"\b(?:hemoglobin|hgb|hb)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "g/dL", "12.0 - 16.5", 12.0, 16.5, 7.5),
    ("Platelets", r"\b(?:platelets|plt)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "x10^9/L", "150 - 450", 150.0, 450.0, 30.0),
    ("Creatinine", r"\b(?:creatinine|cr)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "mg/dL", "0.6 - 1.3", 0.6, 1.3, 3.0),
    ("AST", r"\b(?:ast|sgot)(?:\s*/\s*alt)?\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "U/L", "10 - 40", 10.0, 40.0, 200.0),
    ("ALT", r"\b(?:alt|sgpt)\s*[:=\-]?\s*(?:\d+(?:\.\d+)?\s*/\s*)?(\d+(?:\.\d+)?)", "U/L", "7 - 56", 7.0, 56.0, 200.0),
    ("SpO2", r"\b(?:spo2|o2\s*sat|oxygen\s*saturation)[^0-9\n]{0,20}(\d{2,3})\s*%?", "%", "95 - 100", 95.0, 100.0, 90.0),
    ("Bilirubin", r"\b(?:bilirubin|total bilirubin|tbil)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "mg/dL", "0.1 - 1.2", 0.1, 1.2, 3.0),
    ("CEA", r"\b(?:cea)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "ng/mL", "0.0 - 3.0", 0.0, 3.0, 20.0),
    ("CA-125", r"\b(?:ca[\s\-]?125)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "U/mL", "0 - 35", 0.0, 35.0, 200.0),
    ("PSA", r"\b(?:psa)\s*[:=\-]?\s*(\d+(?:\.\d+)?)", "ng/mL", "0.0 - 4.0", 0.0, 4.0, 20.0),
]

HIGH_IS_ABNORMAL_BIOMARKERS = {"Creatinine", "AST", "ALT", "Bilirubin", "CEA", "CA-125", "PSA"}

NON_DIAGNOSTIC_DISCLAIMER = (
    "Informational support only — not a medical diagnosis. Always review lab results and treatment changes with your oncology team."
)


class ReportService:
    """Stores lab/pathology reports securely, extracts biomarkers, and explains findings safely."""

    def __init__(self) -> None:
        self.circle_service = CareCircleService()
        self.settings = get_settings()
        self.model_router = ModelRouter()

    @staticmethod
    def extract_text_from_bytes(raw_bytes: bytes, mime_type: str) -> str:
        if mime_type == "application/pdf":
            try:
                reader = PdfReader(io.BytesIO(raw_bytes))
                chunks = [page.extract_text() or "" for page in reader.pages[:20]]
                return "\n".join(chunks).strip()[:20000]
            except Exception:
                return ""
        if mime_type.startswith("text/"):
            return raw_bytes.decode("utf-8", errors="replace").strip()[:20000]
        if mime_type.startswith("image/"):
            try:
                from PIL import Image  # type: ignore[import-not-found]
                import pytesseract  # type: ignore[import-not-found]

                with Image.open(io.BytesIO(raw_bytes)) as img:
                    return (pytesseract.image_to_string(img) or "").strip()[:20000]
            except Exception:
                return ""
        return ""

    @staticmethod
    def parse_biomarkers(text: str) -> list[BiomarkerItem]:
        if not text:
            return []
        found: list[BiomarkerItem] = []
        for name, pattern, unit, ref_range, low, high, crit in BIOMARKER_RULES:
            m = re.search(pattern, text, flags=re.IGNORECASE)
            if not m:
                continue
            try:
                val = float(m.group(1))
            except ValueError:
                continue
            flag = "normal"
            if name in HIGH_IS_ABNORMAL_BIOMARKERS:
                if val >= crit:
                    flag = "critical"
                elif val > high:
                    flag = "high"
                elif low > 0 and val < low:
                    flag = "low"
            else:
                if val <= crit:
                    flag = "critical"
                elif val < low:
                    flag = "low"
                elif val > high:
                    flag = "high"
            found.append(
                BiomarkerItem(name=name, value=val, unit=unit, ref_range=ref_range, flag=flag)
            )
        return found

    @staticmethod
    def grade_biomarker_ctcae(name: str, val: float) -> Optional[int]:
        """NCI CTCAE v5 deterministic grading (1-4) for core oncology hematology/organ labs."""
        if name == "ANC":
            if val < 0.5:
                return 4
            if val < 1.0:
                return 3
            if val < 1.5:
                return 2
            if val < 2.0:
                return 1
            return 0
        if name == "Platelets":
            if val < 25.0:
                return 4
            if val < 50.0:
                return 3
            if val < 75.0:
                return 2
            if val < 150.0:
                return 1
            return 0
        if name == "Hemoglobin":
            if val < 8.0:
                return 3
            if val < 10.0:
                return 2
            if val < 12.0:
                return 1
            return 0
        if name == "WBC":
            if val < 1.0:
                return 4
            if val < 2.0:
                return 3
            if val < 3.0:
                return 2
            if val < 4.0:
                return 1
            return 0
        if name in ("AST", "ALT"):
            # Upper limits of normal ~40-56 U/L -> G1 (>1-3x), G2 (>3-5x), G3 (>5-20x)
            uln = 40.0 if name == "AST" else 56.0
            if val > uln * 20:
                return 4
            if val > uln * 5:
                return 3
            if val > uln * 3:
                return 2
            if val > uln:
                return 1
            return 0
        if name == "Creatinine":
            if val > 3.9:
                return 3
            if val > 1.95:
                return 2
            if val > 1.3:
                return 1
            return 0
        if name == "SpO2":
            if val < 90.0:
                return 3
            if val < 95.0:
                return 1
            return 0
        if name == "Bilirubin":
            if val > 3.6:
                return 3
            if val > 1.8:
                return 2
            if val > 1.2:
                return 1
            return 0
        return None

    @staticmethod
    def compute_lab_deltas(reports_desc: list[MedicalReport]) -> list[dict]:
        """Detect significant organ-safety upward trends or marrow drops across consecutive reports."""
        if len(reports_desc) < 2:
            return []
        ordered = sorted(reports_desc, key=lambda r: ensure_utc(r.report_date) or utc_now())
        latest = ordered[-1]
        prev = ordered[-2]
        prev_map = {b.name: b for b in prev.biomarkers}
        warnings: list[dict] = []
        for cur in latest.biomarkers:
            p = prev_map.get(cur.name)
            if p is None or p.value <= 0:
                continue
            pct = round(((cur.value - p.value) / p.value) * 100.0, 1)
            if cur.name in HIGH_IS_ABNORMAL_BIOMARKERS and pct >= 25.0:
                warnings.append({
                    "biomarker": cur.name,
                    "previous_value": p.value,
                    "current_value": cur.value,
                    "unit": cur.unit,
                    "pct_change": pct,
                    "direction": "up",
                    "message": f"{cur.name} rose +{pct}% ({p.value} → {cur.value} {cur.unit})",
                })
            elif cur.name in ("ANC", "Platelets", "WBC", "Hemoglobin") and pct <= -25.0:
                warnings.append({
                    "biomarker": cur.name,
                    "previous_value": p.value,
                    "current_value": cur.value,
                    "unit": cur.unit,
                    "pct_change": pct,
                    "direction": "down",
                    "message": f"{cur.name} dropped {pct}% ({p.value} → {cur.value} {cur.unit})",
                })
        return warnings

    @staticmethod
    def extract_radiology_insights(text: str) -> tuple[list[str], list[str], list[str]]:
        """Extract calm patient-friendly imaging explanations, clinician alerts, and questions."""
        low = (text or "").lower()
        patient_notes: list[str] = []
        clinician_flags: list[str] = []
        extra_questions: list[str] = []

        if "partial interval regression" in low or ("decreased from" in low and "mass" in low) or "shrink" in low:
            patient_notes.append(
                "Good news on scan response: 'partial interval regression' means the treated area has shrunk compared with the earlier scan."
            )
        if "ground-glass" in low or "radiation pneumonitis" in low or "pneumonitis" in low:
            patient_notes.append(
                "Mild patchy lung inflammation ('ground-glass opacities' / early radiation pneumonitis) was noted — this can happen during chest radiation and is important for your care team to monitor."
            )
            clinician_flags.append("Pulmonary Check: Early radiation pneumonitis / ground-glass opacities noted on chest imaging")
            extra_questions.append(
                "My scan mentions patchy lung inflammation (early radiation pneumonitis) — what breathing or cough signs should I report right away?"
            )
        if "port tip" in low or "soft-tissue edema" in low or "subclavian" in low:
            patient_notes.append(
                "Your port catheter tip is positioned properly, with mild surrounding tissue swelling ('soft-tissue edema') that a nurse can inspect gently."
            )
            if "edema" in low:
                clinician_flags.append("Port Check: Mild soft-tissue edema noted around chest port pocket")
        if "no large pleural effusion" in low or "no pericardial" in low:
            patient_notes.append(
                "Reassuringly, no large fluid buildup was seen around the lungs or heart."
            )
        return patient_notes, clinician_flags, extra_questions

    async def generate_plain_summary(
        self, title: str, category: str, text: str, biomarkers: list[BiomarkerItem]
    ) -> tuple[str, list[str]]:
        questions: list[str] = [
            "Are these numbers in a safe range to proceed with my next scheduled treatment cycle?",
            "Do any flagged counts require preventive precautions against infection or fatigue?",
            "Should any supportive medications or dietary hydration habits be adjusted based on this report?",
        ]
        rad_patient_notes, _, rad_questions = self.extract_radiology_insights(text)
        for q in reversed(rad_questions):
            if q not in questions:
                questions.insert(0, q)
        if any(b.name == "Creatinine" and b.flag in ("high", "critical") for b in biomarkers):
            questions.insert(0, "My kidney lab (Creatinine) is mildly elevated — do we need extra hydration or a chemotherapy dose adjustment?")
        if any(b.name == "ANC" and b.flag in ("low", "critical") for b in biomarkers):
            questions.insert(0, "My neutrophil count (ANC) appears low — what fever or infection precautions should I follow right now?")

        if not text and not biomarkers:
            return (
                f"Stored {category.upper()} report '{title}'. This uploaded file is saved securely for your care team; "
                "no embedded text was detected to summarize automatically.",
                questions,
            )

        if self.model_router.is_llm_configured():
            biomarker_lines = "\n".join(
                f"- {b.name}: {b.value} {b.unit} (ref {b.ref_range}, status={b.flag})" for b in biomarkers
            )
            prompt = (
                "You are OncoGuide AI explaining a cancer patient's report in calm, empathetic, plain language.\n"
                "STRICT CLINICAL RULES:\n"
                "1. NEVER diagnose cancer progression or prescribe/change medication doses.\n"
                "2. Translate medical phrasing (such as 'partial interval regression' -> tumor shrinkage, 'ground-glass opacities' -> mild lung inflammation) into reassuring everyday language.\n"
                "3. Keep the summary concise (3-5 short sentences) and note to review findings with the oncology team.\n\n"
                f"Report Title: {title}\nCategory: {category}\n"
                f"Extracted Biomarkers:\n{biomarker_lines or 'None automatically parsed'}\n\n"
                f"Excerpt:\n{text[:3000]}"
            )
            try:
                reply = await self.model_router.complete(
                    [{"role": "user", "content": prompt}], tools=None
                )
                if reply.content and not reply.content.startswith("LLM request failed"):
                    return reply.content.strip(), questions
            except Exception:
                # Fall back cleanly to deterministic radiology/biomarker translation
                pass

        summary_sections: list[str] = []
        if rad_patient_notes:
            summary_sections.extend(rad_patient_notes)
        if biomarkers:
            parts = [f"{b.name} is {b.value} {b.unit} ({b.flag}, ref {b.ref_range})" for b in biomarkers]
            summary_sections.append("Lab values: " + "; ".join(parts) + ".")
        if summary_sections:
            summary = " ".join(summary_sections) + " Informational support only — confirm all findings with your oncology team."
        else:
            snippet = " ".join(text.split())[:260]
            summary = f"Extracted preview from '{title}': {snippet}"
        return summary, questions

    @staticmethod
    def to_out(rep: MedicalReport, *, redact_for_patient: bool = False) -> MedicalReportOut:
        is_held = bool(getattr(rep, "hold_for_clinician_review", False)) and not getattr(rep, "released_to_patient_at", None)
        should_redact = redact_for_patient and is_held
        return MedicalReportOut(
            id=str(rep.id),
            care_circle_id=str(rep.care_circle_id),
            patient_id=str(rep.patient_id),
            uploaded_by_id=str(rep.uploaded_by_id),
            title=rep.title,
            category=rep.category,
            report_date=ensure_utc(rep.report_date) or utc_now(),
            original_filename=rep.original_filename,
            mime_type=rep.mime_type,
            size=rep.size,
            extracted_text_preview="" if should_redact else rep.extracted_text[:400],
            biomarkers=[] if should_redact else [
                BiomarkerOut(
                    **b.model_dump(),
                    ctcae_grade=ReportService.grade_biomarker_ctcae(b.name, b.value),
                )
                for b in rep.biomarkers
            ],
            ai_plain_summary=(
                "Held for Oncologist Review — Your oncology team has received this sensitive report and will walk through it with you directly before full details unlock."
                if should_redact
                else rep.ai_plain_summary
            ),
            doctor_questions=[] if should_redact else rep.doctor_questions,
            cancer_localization=None if should_redact else localization_to_out(getattr(rep, "cancer_localization", None)),
            reviewed_by_id=str(rep.reviewed_by_id) if rep.reviewed_by_id else None,
            reviewed_by_name=rep.reviewed_by_name,
            reviewed_at=ensure_utc(rep.reviewed_at) if rep.reviewed_at else None,
            clinician_note=rep.clinician_note,
            hold_for_clinician_review=is_held,
            released_to_patient_at=ensure_utc(getattr(rep, "released_to_patient_at", None)),
            released_by_name=getattr(rep, "released_by_name", None),
            disclaimer=rep.disclaimer,
            created_at=ensure_utc(rep.created_at) or utc_now(),
        )

    async def upload_report(
        self,
        current_user: User,
        circle_id: str,
        *,
        upload: UploadFile,
        title: str,
        category: str = "cbc",
        report_date: Optional[datetime] = None,
        notes: Optional[str] = None,
        hold_for_clinician_review: bool = False,
        ip_address: Optional[str] = None,
    ) -> MedicalReportOut:
        circle = await self.circle_service.require_access(
            current_user, circle_id, scope="reports", audit_action="upload_report", ip_address=ip_address
        )
        mime = (upload.content_type or "application/octet-stream").split(";")[0].strip().lower()
        if mime not in ALLOWED_REPORT_MIMES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail="Report must be PDF, text, CSV, JPEG, PNG, or WEBP",
            )

        self.settings.reports_dir.mkdir(parents=True, exist_ok=True)
        orig_name = Path(upload.filename or "report.pdf").name[:180]
        ext = Path(orig_name).suffix.lower() or (".pdf" if mime == "application/pdf" else ".bin")
        stored_name = f"{uuid.uuid4().hex}{ext}"
        rel_path = f"reports/{stored_name}"
        root = self.settings.resolved_storage_path.resolve()
        disk_path = (root / rel_path).resolve()
        if not disk_path.is_relative_to(root):
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid storage path")

        buf = bytearray()
        try:
            async with aiofiles.open(disk_path, "wb") as f:
                while True:
                    chunk = await upload.read(65536)
                    if not chunk:
                        break
                    if len(buf) + len(chunk) > self.settings.max_upload_size:
                        raise HTTPException(
                            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                            detail="Report exceeds max upload size",
                        )
                    buf.extend(chunk)
                    await f.write(chunk)
        except HTTPException:
            disk_path.unlink(missing_ok=True)
            raise
        finally:
            await upload.close()

        if len(buf) == 0:
            disk_path.unlink(missing_ok=True)
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Uploaded report file is empty")

        extracted_text = self.extract_text_from_bytes(bytes(buf), mime)
        if notes and notes.strip():
            clean_notes = notes.strip()[:10000]
            extracted_text = f"{extracted_text}\n{clean_notes}".strip()[:20000]
        biomarkers = self.parse_biomarkers(extracted_text)
        summary, questions = await self.generate_plain_summary(title.strip(), category, extracted_text, biomarkers)
        localization = extract_cancer_localization(
            extracted_text,
            diagnosis_hint=circle.diagnosis_summary,
            cancer_type_hint=circle.cancer_type,
            report_title=title.strip(),
        )

        now = utc_now()
        rep = MedicalReport(
            care_circle_id=circle.id,
            patient_id=circle.patient_id,
            uploaded_by_id=current_user.id,
            title=title.strip()[:160],
            category=category,  # type: ignore[arg-type]
            report_date=ensure_utc(report_date) or now,
            original_filename=orig_name,
            stored_filename=stored_name,
            mime_type=mime,
            size=len(buf),
            storage_path=rel_path,
            extracted_text=extracted_text,
            biomarkers=biomarkers,
            ai_plain_summary=summary,
            doctor_questions=questions,
            cancer_localization=localization,
            hold_for_clinician_review=bool(hold_for_clinician_review),
            disclaimer=NON_DIAGNOSTIC_DISCLAIMER,
            created_at=now,
        )
        await rep.insert()
        if localization is not None:
            circle.cancer_localization = localization
            circle.updated_at = now
            await circle.save()
        out = self.to_out(rep)
        staff_recipients = [str(uid) for uid in circle.clinician_ids]
        patient_recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids}]
        if hold_for_clinician_review:
            if staff_recipients:
                await ws_manager.broadcast_to_users(staff_recipients, WSEventType.REPORT_ANALYZED, out.model_dump(mode="json"))
            redacted = self.to_out(rep, redact_for_patient=True)
            await ws_manager.broadcast_to_users(patient_recipients, WSEventType.REPORT_ANALYZED, redacted.model_dump(mode="json"))
        else:
            recipients = [*staff_recipients, *patient_recipients]
            await ws_manager.broadcast_to_users(recipients, WSEventType.REPORT_ANALYZED, out.model_dump(mode="json"))
            await ws_manager.broadcast_to_users(
                recipients,
                WSEventType.CLINICAL_UPDATED,
                {
                    "care_circle_id": str(circle.id),
                    "kind": "report",
                    "report_id": out.id,
                    "cancer_localization": out.cancer_localization.model_dump(mode="json") if out.cancer_localization else None,
                },
            )
        return self.to_out(rep, redact_for_patient=(current_user.role in ("patient", "caregiver")))

    async def list_reports(
        self, current_user: User, circle_id: str, *, ip_address: Optional[str] = None
    ) -> list[MedicalReportOut]:
        circle = await self.circle_service.require_access(
            current_user, circle_id, scope="reports", audit_action="list_reports", ip_address=ip_address
        )
        rows = await MedicalReport.find(MedicalReport.care_circle_id == circle.id).sort("-report_date").to_list()
        redact = current_user.role in ("patient", "caregiver")
        return [self.to_out(r, redact_for_patient=redact) for r in rows]

    async def get_report_file(
        self, current_user: User, report_id: str, *, ip_address: Optional[str] = None
    ) -> tuple[Path, str, str]:
        oid = parse_object_id(report_id, "report_id")
        rep = await MedicalReport.get(oid)
        if rep is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
        await self.circle_service.require_access(
            current_user, str(rep.care_circle_id), scope="reports", audit_action="download_report", ip_address=ip_address
        )
        is_held = bool(getattr(rep, "hold_for_clinician_review", False)) and not getattr(rep, "released_to_patient_at", None)
        if is_held and current_user.role in ("patient", "caregiver"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This report is currently held for oncologist walkthrough before patient download",
            )
        root = self.settings.resolved_storage_path.resolve()
        disk_path = (root / rep.storage_path).resolve()
        if not disk_path.is_relative_to(root) or not disk_path.is_file():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report file missing")
        return disk_path, rep.mime_type, rep.original_filename

    async def delete_report(
        self, current_user: User, report_id: str, *, ip_address: Optional[str] = None
    ) -> dict[str, str]:
        oid = parse_object_id(report_id, "report_id")
        rep = await MedicalReport.get(oid)
        if rep is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
        circle = await self.circle_service.require_access(
            current_user, str(rep.care_circle_id), scope="reports", audit_action="delete_report", ip_address=ip_address
        )
        if current_user.id not in (circle.patient_id, rep.uploaded_by_id) and current_user.id not in circle.clinician_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the patient, uploader, or clinician may delete a report",
            )
        root = self.settings.resolved_storage_path.resolve()
        disk_path = (root / rep.storage_path).resolve()
        if disk_path.is_relative_to(root) and disk_path.is_file():
            disk_path.unlink(missing_ok=True)
        await rep.delete()
        return {"status": "deleted", "report_id": report_id}

    async def review_report(
        self,
        current_user: User,
        report_id: str,
        payload: ReportReviewRequest,
        *,
        ip_address: Optional[str] = None,
    ) -> MedicalReportOut:
        oid = parse_object_id(report_id, "report_id")
        rep = await MedicalReport.get(oid)
        if rep is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found")
        circle = await self.circle_service.require_access(
            current_user, str(rep.care_circle_id), scope="reports", audit_action="review_report", ip_address=ip_address
        )
        if current_user.id not in circle.clinician_ids:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an assigned clinician can mark a report reviewed",
            )
        rep.reviewed_by_id = current_user.id
        rep.reviewed_by_name = current_user.display_name
        rep.reviewed_at = utc_now()
        rep.clinician_note = payload.clinician_note.strip()[:1000] if payload.clinician_note and payload.clinician_note.strip() else None
        if getattr(payload, "release_to_patient", True):
            rep.hold_for_clinician_review = False
            rep.released_to_patient_at = rep.reviewed_at
            rep.released_by_name = current_user.display_name
        await rep.save()
        out = self.to_out(rep)
        recipients = [str(uid) for uid in {circle.patient_id, *circle.caregiver_ids, *circle.clinician_ids}]
        await ws_manager.broadcast_to_users(recipients, WSEventType.REPORT_REVIEWED, out.model_dump(mode="json"))
        return out

    async def release_report_to_patient(
        self,
        current_user: User,
        report_id: str,
        payload: ReportReviewRequest,
        *,
        ip_address: Optional[str] = None,
    ) -> MedicalReportOut:
        return await self.review_report(current_user, report_id, payload, ip_address=ip_address)
