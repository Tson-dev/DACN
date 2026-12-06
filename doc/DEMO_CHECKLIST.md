# Demo Checklist V2

1. Start: `uvicorn backend.main:app --host 0.0.0.0 --port 8000`
2. Login with admin/admin123.
3. Open Admin → Profiles and edit a student.
4. Enter student personal fields and current semester i.
5. Enter transcript grades for HK1–i; leave unknown courses blank.
6. Login as the student and open Dashboard.
7. Submit target GPA and verify predicted GPA, P_raw, P_display, confidence, cutoff i/m and warning.
8. Submit immediately again to verify 429 cooldown with retry seconds.
9. Login as admin and open `/dev/model-lab`.
10. Select lgbm_knn_v2, cutoff, transcript and target.
11. Verify predict and cutoff sweep i=1..7.
12. Verify logout student or direct `/dev/model-lab` access is forbidden.
