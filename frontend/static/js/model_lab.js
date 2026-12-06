document.addEventListener('DOMContentLoaded', async () => {
    const modelSelect = document.getElementById('modelSelect');
    const compareModels = document.getElementById('compareModels');
    const courseGrid = document.getElementById('courseGrid');
    const cutoffSelect = document.getElementById('cutoffSelect');
    const resultDiv = document.getElementById('labResult');
    const cutoffSweepDiv = document.getElementById('cutoffSweep');
    const compareDiv = document.getElementById('compareResults');
    let latestResult = null;
    let latestCutoffSweep = null;
    let latestCurve = null;

    async function post(path, body) {
        const response = await fetch(path, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(body),
        });
        const payload = await response.json();
        if (!response.ok || !payload.success) {
            throw new Error(payload.detail?.message || payload.message || 'Request failed');
        }
        return payload.data;
    }

    const modelsResponse = await fetch('/api/dev/model-lab/models').then(response => response.json());
    if (!modelsResponse.success) {
        resultDiv.textContent = modelsResponse.message || 'Model Lab unavailable';
        return;
    }
    for (const model of modelsResponse.data.models) {
        const option = document.createElement('option');
        option.value = model.model_id;
        option.textContent = model.display_name;
        modelSelect.appendChild(option);
        compareModels.appendChild(option.cloneNode(true));
    }

    const coursesResponse = await fetch('/api/dev/model-lab/courses').then(response => response.json());
    const courses = coursesResponse.success ? coursesResponse.data.courses : [];

    function renderCourses() {
        const cutoff = Number(cutoffSelect.value);
        courseGrid.innerHTML = '<h3>Transcript</h3>';
        courses
            .filter(course => course.semester <= cutoff && course.is_prediction_feature)
            .forEach(course => {
                const label = document.createElement('label');
                label.className = 'form-group';
                label.textContent = `${course.course_code} — ${course.course_name}`;
                const input = document.createElement('input');
                input.type = 'number';
                input.min = '0';
                input.max = '4';
                input.step = '0.01';
                input.dataset.course = course.course_code;
                input.placeholder = 'blank';
                label.appendChild(input);
                courseGrid.appendChild(label);
            });
    }

    function currentInput() {
        const transcript = {};
        courseGrid.querySelectorAll('[data-course]').forEach(input => {
            if (input.value !== '') transcript[input.dataset.course] = Number(input.value);
        });
        return {
            model_id: modelSelect.value,
            transcript,
            cutoff: Number(cutoffSelect.value),
            target_gpa: Number(document.getElementById('targetGpa').value),
            include_neighbors: true,
        };
    }

    function drawCurve(points) {
        const canvas = document.getElementById('probabilityChart');
        const context = canvas.getContext('2d');
        const width = canvas.clientWidth || 600;
        const height = canvas.height;
        canvas.width = width;
        context.clearRect(0, 0, width, height);
        context.beginPath();
        context.strokeStyle = '#2563eb';
        context.lineWidth = 2;
        points.forEach((point, index) => {
            const x = index * width / Math.max(points.length - 1, 1);
            const y = height - (point.result.success_probability / 100) * height;
            if (index === 0) context.moveTo(x, y);
            else context.lineTo(x, y);
        });
        context.stroke();
        latestCurve = points.map(point => ({
            target_gpa: point.x,
            success_probability: point.result.success_probability,
        }));
    }

    function download(filename, content, type) {
        const url = URL.createObjectURL(new Blob([content], {type}));
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 0);
    }

    function csvRow(values) {
        return values.map(value => `"${String(value ?? '').replaceAll('"', '""')}"`).join(',');
    }

    cutoffSelect.addEventListener('change', renderCourses);

    document.getElementById('predictBtn').addEventListener('click', async () => {
        const input = currentInput();
        try {
            const result = await post('/api/dev/model-lab/predict', input);
            latestResult = result;
            resultDiv.innerHTML = `
                <div><strong>Predicted GPA:</strong> ${result.predicted_gpa.toFixed(2)}</div>
                <div><strong>P_raw:</strong> ${result.success_probability.toFixed(1)}%</div>
                <div><strong>P_display:</strong> ${result.adjusted_probability.toFixed(1)}%</div>
                <div><strong>Confidence:</strong> ${result.confidence.toFixed(1)}%</div>
                <div><strong>i/m:</strong> ${result.semesters_completed}/${result.missing_semesters}</div>
                <div><strong>Penalty:</strong> ${result.penalty.toFixed(1)} percentage points</div>
                <div><strong>Nearest neighbors:</strong> ${result.neighbors.length}</div>
                <div><strong>Derived features:</strong> ${JSON.stringify(result.derived)}</div>
                <div>${result.warnings.map(warning => `<p class="alert alert-warning">${warning}</p>`).join('')}</div>
            `;
            const neighborTable = document.createElement('table');
            neighborTable.innerHTML = '<thead><tr><th>Distance</th><th>GPA</th></tr></thead>';
            const rows = document.createElement('tbody');
            result.neighbors.forEach(neighbor => {
                const row = document.createElement('tr');
                const distance = document.createElement('td');
                const gpa = document.createElement('td');
                distance.textContent = neighbor.distance.toFixed(4);
                gpa.textContent = neighbor.gpa.toFixed(3);
                row.append(distance, gpa);
                rows.appendChild(row);
            });
            neighborTable.appendChild(rows);
            resultDiv.appendChild(neighborTable);

            const featureDetails = document.createElement('details');
            const featureSummary = document.createElement('summary');
            const featureVector = document.createElement('pre');
            featureSummary.textContent = 'Feature vector';
            featureVector.textContent = JSON.stringify(
                result.feature_names.map((name, index) => [name, result.feature_vector[index]]),
                null,
                2,
            );
            featureDetails.append(featureSummary, featureVector);
            resultDiv.appendChild(featureDetails);

            latestCutoffSweep = await post('/api/dev/model-lab/cutoff-sweep', {
                model_id: input.model_id,
                transcript: input.transcript,
                target_gpa: input.target_gpa,
                cutoffs: [1, 2, 3, 4, 5, 6, 7],
            });
            cutoffSweepDiv.innerHTML = '<h3>Cutoff sweep</h3>' + latestCutoffSweep.points.map(point =>
                `<div>i=${point.cutoff}: GPA ${point.predicted_gpa.toFixed(2)}, P_raw ${point.success_probability.toFixed(1)}%, P_display ${point.adjusted_probability.toFixed(1)}%, confidence ${point.confidence.toFixed(1)}%</div>`
            ).join('');
        } catch (error) {
            resultDiv.textContent = error.message;
        }
    });

    document.getElementById('curveBtn').addEventListener('click', async () => {
        const input = currentInput();
        try {
            const curve = await post('/api/dev/model-lab/sweep', {
                model_id: input.model_id,
                transcript: input.transcript,
                cutoff: input.cutoff,
                sweep: {feature: 'target_gpa', from: 0.01, to: 4.0, step: 0.05},
            });
            drawCurve(curve.points);
        } catch (error) {
            resultDiv.textContent = error.message;
        }
    });

    document.getElementById('compareBtn').addEventListener('click', async () => {
        const input = currentInput();
        const modelIds = Array.from(compareModels.selectedOptions).map(option => option.value);
        if (modelIds.length < 2) {
            compareDiv.textContent = 'Select at least two registered models to compare.';
            return;
        }
        try {
            const comparison = await post('/api/dev/model-lab/compare', {
                model_ids: modelIds,
                transcript: input.transcript,
                cutoff: input.cutoff,
                target_gpa: input.target_gpa,
            });
            compareDiv.innerHTML = '<h3>Model comparison</h3>' + comparison.results.map(result =>
                `<div>${result.model_id}: GPA ${result.predicted_gpa.toFixed(2)}, P ${result.success_probability.toFixed(1)}%</div>`
            ).join('');
        } catch (error) {
            compareDiv.textContent = error.message;
        }
    });

    document.getElementById('exportJsonBtn').addEventListener('click', () => {
        download('model-lab-results.json', JSON.stringify({
            result: latestResult,
            cutoff_sweep: latestCutoffSweep,
            probability_curve: latestCurve,
        }, null, 2), 'application/json');
    });

    document.getElementById('exportCsvBtn').addEventListener('click', () => {
        if (!latestResult) {
            resultDiv.textContent = 'Run a prediction before exporting.';
            return;
        }
        const rows = [[
            'model_id', 'cutoff', 'predicted_gpa', 'target_gpa',
            'success_probability', 'adjusted_probability', 'confidence',
        ], [
            latestResult.model_id, latestResult.semesters_completed,
            latestResult.predicted_gpa, latestResult.target_gpa,
            latestResult.success_probability, latestResult.adjusted_probability,
            latestResult.confidence,
        ]];
        (latestCutoffSweep?.points || []).forEach(point => rows.push([
            point.model_id, point.cutoff, point.predicted_gpa, latestResult.target_gpa,
            point.success_probability, point.adjusted_probability, point.confidence,
        ]));
        download('model-lab-results.csv', rows.map(csvRow).join('\n'), 'text/csv');
    });

    renderCourses();
});
