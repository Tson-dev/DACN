document.addEventListener('DOMContentLoaded', async () => {
    const profileDiv = document.getElementById('profileData');
    const predictionForm = document.getElementById('predictionForm');
    const resultDiv = document.getElementById('predictionResult');
    const todayDiv = document.getElementById('todayPrediction');
    const errorDiv = document.getElementById('predictionError');

    const profileRes = await api.getProfile();
    if (!profileRes.success) {
        profileDiv.innerHTML = '<div class="empty-state"><p>Profile not found. Please contact admin.</p></div>';
        return;
    }

    const p = profileRes.data;
    const isPending = p.student_code === 'PENDING';

    profileDiv.innerHTML = `
        <div class="profile-grid">
            <div class="profile-item"><div class="label">Student Code</div><div class="value">${p.student_code}</div></div>
            <div class="profile-item"><div class="label">Full Name</div><div class="value">${p.full_name}</div></div>
            <div class="profile-item"><div class="label">Sex</div><div class="value">${p.sex ?? '-'}</div></div>
            <div class="profile-item"><div class="label">Birth place</div><div class="value">${p.birth_place || '-'}</div></div>
            <div class="profile-item"><div class="label">Academic years</div><div class="value">${p.academic_years || '-'}</div></div>
            <div class="profile-item"><div class="label">Current semester / cutoff</div><div class="value">${p.current_semester || '-'}</div></div>
            <div class="profile-item"><div class="label">GPA to date</div><div class="value">${p.gpa_to_date ?? '-'}</div></div>
            <div class="profile-item"><div class="label">Transcript completeness</div><div class="value">${p.transcript_completeness ?? 0}%</div></div>
        </div>
    `;

    if (isPending) {
        predictionForm.style.display = 'none';
        resultDiv.innerHTML = '<div class="alert alert-warning">Your profile is incomplete. Please ask Admin to update your profile.</div>';
        return;
    }

    const todayRes = await api.getTodayPrediction();
    if (todayRes.success && todayRes.data) {
        predictionForm.style.display = 'none';
        const d = todayRes.data;
        const probClass = d.success_probability >= 70 ? 'high' : d.success_probability >= 40 ? 'medium' : 'low';
        resultDiv.innerHTML = `
            <div class="prediction-result">
                <div class="big-number">${d.predicted_gpa.toFixed(2)}</div>
                <div class="label">Predicted GPA</div>
                <div class="probability ${probClass}">${d.success_probability.toFixed(1)}% chance to reach ${d.target_gpa.toFixed(2)}</div>
                <div class="label">Based on ${d.similar_student_count} similar students</div>
                <div class="label">i=${d.semesters_completed ?? '-'}, m=${d.missing_semesters ?? '-'}, confidence=${d.confidence?.toFixed(1) ?? '-'}%</div>
                <div class="label">Adjusted probability: ${d.adjusted_probability?.toFixed(1) ?? d.success_probability.toFixed(1)}%</div>
                <div class="label">Model: ${d.model_id || '-'} ${d.model_version || ''}</div>
                <div class="label">i=${d.semesters_completed ?? '-'}, m=${d.missing_semesters ?? '-'}, confidence=${d.confidence?.toFixed(1) ?? '-'}%</div>
                <div class="label">Adjusted probability: ${d.adjusted_probability?.toFixed(1) ?? d.success_probability.toFixed(1)}%</div>
                <div class="label">Model: ${d.model_id || '-'} ${d.model_version || ''}</div>
                <div class="label" style="margin-top:.5rem">Prediction made on ${d.prediction_date}</div>
            </div>
        `;
    }

    predictionForm.addEventListener('submit', async (e) => {
        e.preventDefault();
        const targetGpa = parseFloat(document.getElementById('targetGpa').value);
        errorDiv.style.display = 'none';

        if (targetGpa <= 0 || targetGpa > 4.0) {
            errorDiv.textContent = 'Target GPA must be between 0 and 4.0';
            errorDiv.style.display = 'block';
            return;
        }

        const btn = predictionForm.querySelector('button');
        btn.disabled = true;
        btn.textContent = 'Predicting...';

        const res = await api.createPrediction(targetGpa);
        btn.disabled = false;
        btn.textContent = 'Predict';

        if (res.success) {
            predictionForm.style.display = 'none';
            const d = res.data;
            const probClass = d.success_probability >= 70 ? 'high' : d.success_probability >= 40 ? 'medium' : 'low';
            resultDiv.innerHTML = `
                <div class="prediction-result">
                    <div class="big-number">${d.predicted_gpa.toFixed(2)}</div>
                    <div class="label">Predicted GPA</div>
                    <div class="probability ${probClass}">${d.success_probability.toFixed(1)}% chance to reach ${d.target_gpa.toFixed(2)}</div>
                    <div class="label">Based on ${d.similar_student_count} similar students</div>
                </div>
            `;
        } else {
            errorDiv.textContent = res.message || res.detail?.message || 'Prediction failed';
            errorDiv.style.display = 'block';
        }
    });
});
