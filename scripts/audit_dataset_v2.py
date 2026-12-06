import hashlib
import json
from pathlib import Path

import pandas as pd


BASE = Path(__file__).resolve().parents[1]
CODED = BASE / "TrainingData" / "Dataset on determinants of cumulative academic per" / "repository" / "data" / "02_processed_dataset_harmonized_coded.xlsx"
LABELED = BASE / "TrainingData" / "Dataset on determinants of cumulative academic per" / "repository" / "data" / "01_processed_dataset_labeled.xlsx"
DICTIONARY = BASE / "TrainingData" / "Dataset on determinants of cumulative academic per" / "repository" / "data" / "03_course_dictionary.xlsx"


COURSE_NAMES = {
    "FE_TM_1": "Theoretical Mechanics",
    "GE_NDSE_1": "National Defense and Security Education",
    "FE_DG_1": "Descriptive Geometry",
    "GE_GC_1": "General Chemistry",
    "FL_E1_1": "English 1",
    "GE_AM1_1": "Advanced Mathematics 1 (Calculus I)",
    "GE_P1_1": "Physics 1",
    "FE_TMach_2": "Theory of Machines",
    "SM_AEE_2": "Automotive Electrical and Electronics",
    "FE_ET_2": "Engineering Thermodynamics",
    "FE_SM_2": "Strength of Materials",
    "FL_E2_2": "English 2",
    "GE_AM2_2": "Advanced Mathematics 2 (Calculus II)",
    "FE_MS_2": "Materials Science",
    "FE_ED_2": "Engineering Drawing",
    "FE_MC_3": "Mechatronics",
    "FE_PMM_3": "Principles of Machinery & Machine Elements",
    "FE_H_3": "Hydraulics",
    "GE_BI_3": "Basic Informatics",
    "FL_E3_3": "English 3",
    "GE_GP_4": "General Politics",
    "SM_AC_4": "Automotive Construction",
    "SK_CS_4": "Communication Skills",
    "FE_ME_4": "Measurement Engineering",
    "SM_AET_4": "Automotive Engine Theory",
    "FL_E4_4": "English 4",
    "SK_SE_5": "Safety and Environment",
    "FE_CAD_5": "CAD (Computer-Aided Design)",
    "SK_MO_5": "Management and Organization",
    "PI_AEE_5": "Automotive Electricity Experiment",
    "FL_E5_5": "English 5",
    "GE_P2_5": "Physics 2",
    "GE_RG_5": "Revolutionary Guidelines",
    "PI_MEP_5": "Machine Elements Project",
    "SM_FAD_6": "Fundamentals of Automotive Design",
    "SM_AS_6": "Automotive Systems",
    "SM_AStr_6": "Automotive Structures",
    "SM_APC_6": "Automotive Parts and Components",
    "SM_WD_6": "Workshop Design",
    "SM_AH_6": "Automotive Hydraulics",
    "PI_APE_6": "Automotive Practice and Experiment",
    "FL_ESP_6": "English for Specific Purposes (Automotive)",
    "PI_AMP_6": "Advanced Automotive Electricity Practice",
    "SM_AT_7": "Automotive Topics",
    "SM_TD_7": "Technical Diagnostics",
    "SM_AECS_7": "Automotive Electronic Control Systems",
    "SM_AMRT_7": "Automotive Maintenance & Repair Techniques",
    "PI_AAEP_7": "Automotive Major Project",
    "PI_IP_8": "Internship / Practicum",
    "PI_CPGT_8": "Capstone Project / Graduation Thesis",
}


def main() -> None:
    coded = pd.read_excel(CODED)
    labeled = pd.read_excel(LABELED)
    course_columns = [column for column in coded.columns if "_" in column and column not in {
        "BirthPlace", "Academic Years", "ScholarshipRecipientsCount", "DisciplineForm", "DisciplineTypeName"
    } and column not in {"GPA", "Sex"}]
    courses = []
    for code in course_columns:
        if code.rsplit("_", 1)[-1].isdigit():
            semester = int(code.rsplit("_", 1)[-1])
            group = code.split("_", 1)[0]
            is_feature = semester <= 7 and group != "PI"
            courses.append({
                "course_code": code,
                "course_name": COURSE_NAMES.get(code, code),
                "semester": semester,
                "group": group,
                "is_prediction_feature": bool(is_feature),
                "description": "Coded course result for V2 cutoff-aware prediction",
            })

    if len(courses) != 50 or set(COURSE_NAMES) != {course["course_code"] for course in courses}:
        raise ValueError("Course-name mapping does not match the canonical 50-course schema")

    course_by_code = {course["course_code"]: course for course in courses}
    feature_spec = {
        "feature_version": "v2_cutoff",
        "canonical_dataset": "02_processed_dataset_harmonized_coded.xlsx",
        "display_dataset": "01_processed_dataset_labeled.xlsx",
        "supported_cutoffs": [1, 2, 3, 4, 5, 6, 7],
        "default_cutoff": 4,
        "target": "GPA",
        "target_range": [0.0, 4.0],
        "missing_semantics": "NULL + missing indicator; coded 0 is a real grade",
        "excluded": ["GPA", "Sex", "Academic Years", "ScholarshipRecipientsCount", "DisciplineForm", "DisciplineTypeName"],
        "courses": courses,
        "course_by_code": course_by_code,
        "derived_features": ["gpa_to_date", "failed_count", "missing_count", "trend", "cutoff_i", "missing_semesters_m"],
    }

    (BASE / "data").mkdir(parents=True, exist_ok=True)
    (BASE / "data" / "course_catalog.json").write_text(json.dumps({
        "courses": courses,
        "course_count": len(courses),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (BASE / "data" / "feature_spec_v2.json").write_text(json.dumps(feature_spec, ensure_ascii=False, indent=2), encoding="utf-8")

    sha = hashlib.sha256(CODED.read_bytes()).hexdigest()
    course_codes = [course["course_code"] for course in courses]
    coded_missing = int(coded[course_codes].isna().sum().sum())
    coded_zeros = int((coded[course_codes] == 0).sum().sum())
    labeled_courses = [column for column in labeled.columns if column not in {
        "BirthPlace", "Sex", "Academic Years", "GPA", "ScholarshipRecipientsCount",
        "DisciplineForm", "DisciplineTypeName",
    }]
    labeled_missing = int(labeled[labeled_courses].isna().sum().sum())
    duplicate_count = int(coded.duplicated().sum())

    audit = f"""# Data Audit V2

## Canonical data
- Canonical ML dataset: `{CODED.relative_to(BASE).as_posix()}`
- Display/labeled dataset: `{LABELED.relative_to(BASE).as_posix()}`
- Course dictionary: `{DICTIONARY.relative_to(BASE).as_posix()}`
- SHA-256: `{sha}`
- Coded shape: {coded.shape[0]} rows × {coded.shape[1]} columns
- Labeled shape: {labeled.shape[0]} rows × {labeled.shape[1]} columns
- Coded course cells: {len(course_codes) * len(coded)}; NULL values: {coded_missing}; zero grades: {coded_zeros}
- Labeled course cells: {len(labeled_courses) * len(labeled)}; NULL values: {labeled_missing}

## Decisions
- The coded file contains no NULL course values; zero values are retained as grades because zero is within the source grade scale. Blank transcript values entered in the application remain NULL with a missing indicator.
- The labeled workbook has missing course cells, but the coded workbook is harmonized across curriculum versions and does not provide row-wise NULL markers. Labeled NULLs are not converted into coded NULLs because that would assert equivalence not represented by the coded schema.
- The coded file is canonical for ML; the labeled file is used for display and name mapping.
- Exact duplicate rows: {duplicate_count}; training removes this one duplicate before splitting (N={len(coded) - duplicate_count}).
- GPA range in coded data: {float(coded['GPA'].min()):.6f}–{float(coded['GPA'].max()):.6f}.
- Supported cutoffs: i = 1..7; i = 8 is forbidden to prevent target leakage.
- Course catalog: {len(courses)} coded course columns.
- The 26 HK1–4 course names are mapped from the SRS; remaining names follow the dataset course dictionary.
- Practice/project/internship group courses are excluded from prediction features; other supported courses are cutoff-filtered.
- GPA formula/credit weighting is not verifiable from the supplied data dictionary; predictions use the published GPA target without recomputing it.
- Sex and Academic Years are excluded; outcome/disqualification fields and courses after cutoff are excluded.
- Existing database and model artifact must remain recoverable from `data/backups/` before reset.
"""
    (BASE / "doc" / "DATA_AUDIT.md").write_text(audit, encoding="utf-8")


if __name__ == "__main__":
    main()
