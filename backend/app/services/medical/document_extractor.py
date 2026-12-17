"""Deterministic (+ optional LLM) clinical document extraction for chart auto-fill and care workflows."""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import re
from typing import Any, Optional

FREQUENCY_SLOTS: dict[str, list[str]] = {
    "1-0-0": ["08:00"],
    "0-1-0": ["13:00"],
    "0-0-1": ["21:00"],
    "1-0-1": ["08:00", "20:00"],
    "1-1-0": ["08:00", "13:00"],
    "0-1-1": ["13:00", "21:00"],
    "1-1-1": ["08:00", "14:00", "20:00"],
    "1-1-1-1": ["08:00", "12:00", "16:00", "20:00"],
    "od": ["08:00"],
    "qd": ["08:00"],
    "hs": ["21:00"],
    "qhs": ["21:00"],
    "bd": ["08:00", "20:00"],
    "bid": ["08:00", "20:00"],
    "tid": ["08:00", "14:00", "20:00"],
    "tds": ["08:00", "14:00", "20:00"],
    "qid": ["08:00", "12:00", "16:00", "20:00"],
    "qds": ["08:00", "12:00", "16:00", "20:00"],
}

CANCER_TYPE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(?:non[\s\-]?small cell lung|nsclc|tcga[\s\-]?luad|lung adenocarcinoma|pulmonary adenocarcinoma|adenocarcinoma(?: arising)? in (?:the )?(?:right|left)? ?(?:upper|middle|lower)? ?lobe)\b", re.I), "Non-Small Cell Lung Cancer"),
    (re.compile(r"\b(?:lung|pulmonary|(?:left|right)\s+(?:upper|middle|lower)\s+lobe)\b[\s\S]{0,140}?\badeno(?:carcinoma|squamous)\b", re.I), "Non-Small Cell Lung Cancer"),
    (re.compile(r"\b(?:small cell lung cancer|sclc)\b", re.I), "Small Cell Lung Cancer"),
    (re.compile(r"\b(?:infiltrating|invasive) ductal carcinoma\b|\bbreast (?:cancer|carcinoma|adenocarcinoma)\b|\bher2\+?\s*(?:idc|breast)\b", re.I), "Breast Cancer"),
    (re.compile(r"\b(?:colorectal|sigmoid colon|colon|rectal) adenocarcinoma\b|\b(?:colorectal|colon|rectal) cancer\b", re.I), "Colorectal Cancer"),
    (re.compile(r"\bhepatocellular carcinoma\b|\bcholangiocarcinoma\b|\bliver cancer\b", re.I), "Hepatocellular Carcinoma (Liver)"),
    (re.compile(r"\bpancreatic adenocarcinoma\b|\bpancreatic cancer\b", re.I), "Pancreatic Cancer"),
    (re.compile(r"\b(?:gastric|stomach) adenocarcinoma\b|\b(?:gastric|stomach) cancer\b", re.I), "Gastric Cancer"),
    (re.compile(r"\bprostate adenocarcinoma\b|\bprostate cancer\b", re.I), "Prostate Cancer"),
    (re.compile(r"\bovarian (?:serous )?carcinoma\b|\bovarian cancer\b|\bcervical (?:squamous )?carcinoma\b", re.I), "Gynecologic Oncology"),
    (re.compile(r"\brenal cell carcinoma\b|\bkidney cancer\b|\burothelial carcinoma\b", re.I), "Renal / Urothelial Cancer"),
    (re.compile(r"\bglioblastoma\b|\bastrocytoma\b|\bmeningioma\b", re.I), "CNS / Brain Tumor"),
    (re.compile(r"\b(?:acute|chronic) (?:myeloid|lymphoblastic|lymphocytic) leukemia\b|\bhodgkin lymphoma\b|\bnon[\s\-]?hodgkin lymphoma\b|\bmultiple myeloma\b", re.I), "Hematologic Malignancy"),
    (re.compile(r"\bpapillary thyroid carcinoma\b|\bsquamous cell carcinoma of (?:head|neck|tongue|larynx|oropharynx)\b", re.I), "Head & Neck / Thyroid Cancer"),
]

REGIMEN_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bpaclitaxel\s*\+\s*carboplatin(?:\s*\+\s*thoracic\s*rt)?\b", re.I), "Paclitaxel + Carboplatin"),
    (re.compile(r"\b(?:carboplatin\s*\+\s*paclitaxel|carbo\s*/\s*taxol)\b", re.I), "Paclitaxel + Carboplatin"),
    (re.compile(r"\bm?folfox[\s\-]?6?\b", re.I), "FOLFOX-6"),
    (re.compile(r"\bfolfirinox\b", re.I), "FOLFIRINOX"),
    (re.compile(r"\bfolfiri\b", re.I), "FOLFIRI"),
    (re.compile(r"\bcapox\b|\bxelox\b", re.I), "CAPOX"),
    (re.compile(r"\bac[\s\-]?t\b", re.I), "AC-T"),
    (re.compile(r"\batezolizumab\s*\+\s*bevacizumab\b", re.I), "Atezolizumab + Bevacizumab"),
    (re.compile(r"\b(osimertinib|durvalumab|pembrolizumab|nivolumab|trastuzumab|rituximab|imatinib|capecitabine|gemcitabine)\b", re.I), ""),
]

COMMON_DRUG_NAMES = (
    "Ondansetron|Pantoprazole|Gabapentin|Dexamethasone|Metoclopramide|Aprepitant|"
    "Filgrastim|Pegfilgrastim|Paracetamol|Acetaminophen|Omeprazole|Rabeprazole|"
    "Loperamide|Pregabalin|Morphine|Tramadol|Domperidone|Paclitaxel|Carboplatin|"
    "Capecitabine|Osimertinib|Letrozole|Tamoxifen|Levofloxacin|Cefepime"
)

MED_LINE_RE = re.compile(
    rf"\b(?P<name>{COMMON_DRUG_NAMES})\b"
    rf"(?:\s+(?P<dosage>\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units|IU)))?"
    rf"[^\n]{{0,50}}?"
    rf"\b(?P<freq>1-0-1|1-0-0|0-0-1|0-1-0|1-1-0|0-1-1|1-1-1-1|1-1-1|OD|QD|BD|BID|TID|TDS|QID|QDS|HS|QHS|PRN)\b"
    rf"(?P<tail>[^\n]{{0,90}})",
    re.I,
)

ALT_TIME_MED_RE = re.compile(
    r"(?:^|\n|\-\s*)\s*(?:Tab\.?|Cap\.?|Inj\.?|Syr\.?)?\s*"
    r"(?P<name>[A-Z][A-Za-z0-9\-]{2,28})\s+"
    r"(?P<dosage>\d+(?:\.\d+)?\s*(?:mg|mcg|g|ml|units|IU))\b"
    r"(?P<tail>[^\n]{0,100})",
    re.M,
)

STAGE_PATTERNS = [
    re.compile(r"\b(Stage\s+(?:I{1,3}|IV|0)[A-C]?)\b", re.I),
    re.compile(r"\b([cpy]?T[0-4][a-d]?(?:\s+[cpy]?N[0-3][a-c]?)?(?:\s+[cpy]?M[01][a-c]?)?)\b"),
]


@dataclass
class SuggestedMedication:
    name: str
    dosage: str = "As directed"
    frequency_code: str = "OD"
    schedule_times: list[str] = field(default_factory=lambda: ["08:00"])
    instructions: Optional[str] = None


@dataclass
class ExtractedChartData:
    cancer_type: Optional[str] = None
    stage: Optional[str] = None
    diagnosis_summary: Optional[str] = None
    regimen_name: Optional[str] = None
    allergies: list[str] = field(default_factory=list)
    emergency_contact_name: Optional[str] = None
    emergency_contact_phone: Optional[str] = None
    suggested_medications: list[SuggestedMedication] = field(default_factory=list)
    suggested_discharge: Optional[dict[str, str]] = None


def _clean_line(val: str, limit: int = 240) -> str:
    return re.sub(r"\s+", " ", val or "").strip()[:limit]


def _extract_stage(text: str) -> Optional[str]:
    if not text:
        return None
    m1 = STAGE_PATTERNS[0].search(text)
    if m1:
        raw = m1.group(1)
        parts = raw.split()
        if len(parts) == 2:
            return f"Stage {parts[1].upper()}"
        return _clean_line(raw, 40)
    m2 = re.search(r"\b([cpy]?T[1-4][a-d]?(?:\s*,?\s*[cpy]?N[0-3][a-c]?)?(?:\s*,?\s*[cpy]?M[01][a-c]?)?)\b", text)
    if m2:
        val = re.sub(r"\s*,\s*", " ", _clean_line(m2.group(1), 40))
        if len(val) >= 3:
            return val
    return None


def _extract_cancer_type(text: str, title: str = "") -> Optional[str]:
    corpus = f"{title or ''}\n{text or ''}"
    for pattern, normalized in CANCER_TYPE_PATTERNS:
        if pattern.search(corpus):
            return normalized
    low = corpus.lower()
    if "adenocarcinoma" in low and any(w in low for w in ("lung", "pulmonary", "bronchus", "upper lobe", "lower lobe", "middle lobe")):
        return "Non-Small Cell Lung Cancer"
    for m in re.finditer(r"(?:pre-op diagnosis|final diagnosis|diagnosis)\s*[:\-]\s*([^\n]{4,110})", corpus, re.I):
        cand = _clean_line(m.group(1), 100)
        if (
            cand
            and not cand.endswith(":")
            and not re.match(r"^[a-f]:\s*", cand, re.I)
            and not any(bad in cand.lower() for bad in ("rule out", "pending", "negative for", "lymph node", "biopsy"))
        ):
            return cand
    return None


def _extract_regimen(text: str) -> Optional[str]:
    if not text:
        return None
    reg_line = re.search(r"(?:regimen|chemotherapy|therapy|treatment)\s*[:\-]\s*([^\n]{3,110})", text, re.I)
    if reg_line:
        cand = _clean_line(reg_line.group(1), 110)
        if len(cand) >= 4 and "planned" not in cand.lower():
            return cand
    for pat, label in REGIMEN_PATTERNS:
        m = pat.search(text)
        if m:
            return label or m.group(1).strip().title()
    return None


def _extract_allergies(text: str) -> list[str]:
    if not text:
        return []
    m = re.search(r"\ballerg(?:y|ies)\s*[:\-]\s*([^\n]{2,140})", text, re.I)
    if not m:
        return []
    raw = m.group(1).strip()
    if any(none_kw in raw.lower() for none_kw in ("none", "nkda", "no known", "nil", "n/a")):
        return []
    items = [_clean_line(part, 50) for part in re.split(r"[,;/]", raw)]
    return [it for it in items if len(it) >= 2][:10]


def _extract_emergency_contact(text: str) -> tuple[Optional[str], Optional[str]]:
    if not text:
        return None, None
    name_m = re.search(r"\bemergency\s+contact(?:\s+name)?\s*[:\-]\s*([^\n|,]{2,70})", text, re.I)
    phone_m = re.search(r"(?:emergency\s+(?:phone|tel|mobile|number)|contact\s+phone)\s*[:\-]\s*(\+?[\d\-\s()]{7,24})", text, re.I)
    name = _clean_line(name_m.group(1), 70) if name_m else None
    phone = _clean_line(phone_m.group(1), 32) if phone_m else None
    return name, phone


def _extract_diagnosis_summary(text: str, cancer_type: Optional[str], stage: Optional[str]) -> Optional[str]:
    if not text:
        return None
    for pat in (
        re.compile(r"(?:final pathologic diagnosis|final diagnosis|histopathologic(?:al)? diagnosis|impression)\s*[:\-]?\s*\n?\s*([^\n]{12,240})", re.I),
        re.compile(r"\b(?:lung\s+)?adenocarcinoma[^\n]{5,200}", re.I),
        re.compile(r"\b(?:tumor size|primary\s+[^\n]{0,40}mass)[^\n]{5,180}", re.I),
    ):
        m = pat.search(text)
        if m:
            snippet = _clean_line(m.group(1) if m.lastindex else m.group(0), 260)
            if len(snippet) >= 12 and "present" not in snippet.lower():
                return snippet
    if cancer_type and stage:
        return f"{stage} {cancer_type}"
    return cancer_type


def extract_suggested_medications(text: str, category: str = "other") -> list[SuggestedMedication]:
    """Parse structured drug schedules (`1-0-1`, `BD`, `08:00`) from prescription or discharge docs."""
    if not text:
        return []
    found: list[SuggestedMedication] = []
    seen: set[str] = set()

    for m in MED_LINE_RE.finditer(text):
        name = _clean_line(m.group("name"), 80).title()
        if name.lower() in seen:
            continue
        dosage = _clean_line(m.group("dosage") or "As directed", 50)
        freq_raw = (m.group("freq") or "OD").upper()
        tail = _clean_line(m.group("tail") or "", 140)
        slots = list(FREQUENCY_SLOTS.get(freq_raw.lower(), ["08:00"]))
        explicit_times = re.findall(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", tail)
        if explicit_times:
            slots = [f"{int(hh):02d}:{mm}" for hh, mm in explicit_times[:4]]
        seen.add(name.lower())
        found.append(
            SuggestedMedication(
                name=name,
                dosage=dosage,
                frequency_code=freq_raw,
                schedule_times=slots,
                instructions=tail or f"{freq_raw} per clinical document",
            )
        )

    if category in ("prescription", "discharge") and not found:
        for m in ALT_TIME_MED_RE.finditer(text):
            name = _clean_line(m.group("name"), 80)
            if name.lower() in ("serum", "total", "tumor", "primary", "specimen", "lymph", "patient"):
                continue
            if name.lower() in seen:
                continue
            dosage = _clean_line(m.group("dosage"), 50)
            tail = _clean_line(m.group("tail") or "", 140)
            freq_m = re.search(r"\b(1-0-1|1-0-0|0-0-1|0-1-0|1-1-1-1|1-1-1|OD|BD|BID|TID|QID|HS)\b", tail, re.I)
            explicit_times = re.findall(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", tail)
            if not freq_m and not explicit_times:
                continue
            freq_code = (freq_m.group(1).upper() if freq_m else "Scheduled")
            slots = (
                [f"{int(hh):02d}:{mm}" for hh, mm in explicit_times[:4]]
                if explicit_times
                else list(FREQUENCY_SLOTS.get(freq_code.lower(), ["08:00"]))
            )
            seen.add(name.lower())
            found.append(
                SuggestedMedication(
                    name=name,
                    dosage=dosage,
                    frequency_code=freq_code,
                    schedule_times=slots,
                    instructions=tail or None,
                )
            )
    return found[:12]


def extract_discharge_fields(text: str, category: str) -> Optional[dict[str, str]]:
    """Extract structured admission/discharge advice when present."""
    if not text:
        return None
    low = text.lower()
    if category != "discharge" and "discharge summary" not in low and "home care instructions" not in low:
        return None
    out: dict[str, str] = {}
    field_patterns = {
        "final_diagnosis": r"(?:final\s+diagnosis)\s*[:\-]\s*([^\n]{3,200})",
        "discharge_vitals": r"(?:discharge\s+vitals|vitals\s+at\s+discharge)\s*[:\-]\s*([^\n]{3,200})",
        "home_care_instructions": r"(?:home\s+care\s+instructions|discharge\s+instructions)\s*[:\-]\s*([^\n]{4,350})",
        "red_flag_warnings": r"(?:red[\s\-]?flag\s+warnings?|when\s+to\s+call|return\s+if)\s*[:\-]\s*([^\n]{4,300})",
        "procedures_done": r"(?:procedures?\s+done)\s*[:\-]\s*([^\n]{4,300})",
    }
    for key, pat in field_patterns.items():
        m = re.search(pat, text, re.I)
        if m:
            out[key] = _clean_line(m.group(1), 320)
    return out or None


def extract_chart_fields_from_text(
    text: str,
    *,
    report_title: str = "",
    category: str = "other",
) -> ExtractedChartData:
    """Deterministically extract patient chart metadata, Rx schedules, and discharge notes."""
    cancer_type = _extract_cancer_type(text, report_title)
    stage = _extract_stage(text)
    regimen_name = _extract_regimen(text)
    diagnosis_summary = _extract_diagnosis_summary(text, cancer_type, stage)
    allergies = _extract_allergies(text)
    ec_name, ec_phone = _extract_emergency_contact(text)
    suggested_meds = extract_suggested_medications(text, category)
    suggested_discharge = extract_discharge_fields(text, category)
    return ExtractedChartData(
        cancer_type=cancer_type,
        stage=stage,
        diagnosis_summary=diagnosis_summary,
        regimen_name=regimen_name,
        allergies=allergies,
        emergency_contact_name=ec_name,
        emergency_contact_phone=ec_phone,
        suggested_medications=suggested_meds,
        suggested_discharge=suggested_discharge,
    )


async def extract_from_document_async(
    model_router: Any,
    *,
    title: str,
    category: str,
    text: str,
) -> ExtractedChartData:
    """Run deterministic extraction first and optionally fill gaps via LLM JSON extraction."""
    result = extract_chart_fields_from_text(text, report_title=title, category=category)
    if not text or model_router is None or not model_router.is_llm_configured():
        return result

    need_llm = (
        not result.cancer_type
        or not result.stage
        or not result.regimen_name
        or (category in ("prescription", "discharge") and not result.suggested_medications)
    )
    if not need_llm:
        return result

    prompt = (
        "Extract factual oncology intake fields from this clinical document as strict JSON ONLY.\n"
        "Use null if unknown — NEVER guess or invent values.\n"
        "JSON schema:\n"
        '{"cancer_type": str|null, "stage": str|null, "diagnosis_summary": str|null, '
        '"regimen_name": str|null, "allergies": [str], '
        '"medications": [{"name": str, "dosage": str, "frequency_code": str}]}\n\n'
        f"Title: {title}\nCategory: {category}\nExcerpt:\n{text[:2500]}"
    )
    try:
        reply = await model_router.complete([{"role": "user", "content": prompt}], tools=None)
        raw = (reply.content or "").strip()
        m = re.search(r"\{[\s\S]*\}", raw)
        if not m:
            return result
        parsed = json.loads(m.group(0))
        if not isinstance(parsed, dict):
            return result
        if not result.cancer_type and isinstance(parsed.get("cancer_type"), str):
            result.cancer_type = _clean_line(parsed["cancer_type"], 110) or None
        if not result.stage and isinstance(parsed.get("stage"), str):
            result.stage = _clean_line(parsed["stage"], 50) or None
        if not result.diagnosis_summary and isinstance(parsed.get("diagnosis_summary"), str):
            result.diagnosis_summary = _clean_line(parsed["diagnosis_summary"], 280) or None
        if not result.regimen_name and isinstance(parsed.get("regimen_name"), str):
            result.regimen_name = _clean_line(parsed["regimen_name"], 110) or None
        if not result.allergies and isinstance(parsed.get("allergies"), list):
            result.allergies = [_clean_line(str(x), 50) for x in parsed["allergies"] if str(x).strip()][:8]
        if not result.suggested_medications and isinstance(parsed.get("medications"), list):
            for item in parsed["medications"][:8]:
                if not isinstance(item, dict) or not item.get("name"):
                    continue
                fc = _clean_line(str(item.get("frequency_code") or "OD"), 20).upper()
                slots = list(FREQUENCY_SLOTS.get(fc.lower(), ["08:00"]))
                result.suggested_medications.append(
                    SuggestedMedication(
                        name=_clean_line(str(item["name"]), 80),
                        dosage=_clean_line(str(item.get("dosage") or "As directed"), 50),
                        frequency_code=fc,
                        schedule_times=slots,
                    )
                )
    except Exception:
        pass
    return result
