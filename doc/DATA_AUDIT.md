# Data Audit V2

## Canonical data
- Canonical ML dataset: `TrainingData/Dataset on determinants of cumulative academic per/repository/data/02_processed_dataset_harmonized_coded.xlsx`
- Display/labeled dataset: `TrainingData/Dataset on determinants of cumulative academic per/repository/data/01_processed_dataset_labeled.xlsx`
- Course dictionary: `TrainingData/Dataset on determinants of cumulative academic per/repository/data/03_course_dictionary.xlsx`
- SHA-256: `0b494d43d1a1b001b92a05bd7bef2772c6858e6039fef4c08f34173d0f097ad2`
- Coded shape: 1656 rows × 57 columns
- Labeled shape: 1656 rows × 57 columns
- Coded course cells: 82800; NULL values: 0; zero grades: 3118
- Labeled course cells: 82800; NULL values: 16955

## Decisions
- The coded file contains no NULL course values; zero values are retained as grades because zero is within the source grade scale. Blank transcript values entered in the application remain NULL with a missing indicator.
- The labeled workbook has missing course cells, but the coded workbook is harmonized across curriculum versions and does not provide row-wise NULL markers. Labeled NULLs are not converted into coded NULLs because that would assert equivalence not represented by the coded schema.
- The coded file is canonical for ML; the labeled file is used for display and name mapping.
- Exact duplicate rows: 1; training removes this one duplicate before splitting (N=1655).
- GPA range in coded data: 0.000000–3.480769.
- Supported cutoffs: i = 1..7; i = 8 is forbidden to prevent target leakage.
- Course catalog: 50 coded course columns.
- The 26 HK1–4 course names are mapped from the SRS; remaining names follow the dataset course dictionary.
- Practice/project/internship group courses are excluded from prediction features; other supported courses are cutoff-filtered.
- GPA formula/credit weighting is not verifiable from the supplied data dictionary; predictions use the published GPA target without recomputing it.
- Sex and Academic Years are excluded; outcome/disqualification fields and courses after cutoff are excluded.
- Existing database and model artifact must remain recoverable from `data/backups/` before reset.
