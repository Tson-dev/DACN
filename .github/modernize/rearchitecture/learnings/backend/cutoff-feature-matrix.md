# Cutoff Feature Matrix

Keep real coded grade 0 distinct from missing values and build missing indicators for every active course.

## What Happened

The V2 implementation initially risked replacing zero grades with missing values. The training implementation was corrected to preserve 0 and let only NaN become missing.

## Takeaway

For cutoff i, include only course columns with semester <= i, append one missing indicator per active course, and append derived GPA/count/trend/cutoff features. Never include i=8 or courses after i.

## History
- 2026-12-06 (DACN/V2): initial implementation
