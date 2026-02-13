// Global Data
let currentLessonContext = "";
let currentLessonData = null;
let timerInterval;
let studyTimeSeconds = 0;
let currentExerciseStep = 0;

document.addEventListener('DOMContentLoaded', () => {
    showSection('dashboard-home');
    loadChart();
});

async function generateLesson() {
    const subject = document.getElementById('lesson-subject').value;
    const topic = document.getElementById('lesson-topic').value;

    if (!topic) {
        alert("Ju lutem shkruani një temë!");
        return;
    }

    document.getElementById('loading-spinner').style.display = 'block';
    document.getElementById('generate-btn').disabled = true;

    try {
        const response = await fetch('/generate_lesson', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ topic, subject })
        });

        const data = await response.json();

        if (data.error) {
            alert("Gabim: " + data.error);
        } else {
            currentLessonData = data;
            currentLessonContext = data.content;
            renderLesson(topic, data);
        }

    } catch (e) {
        console.error(e);
        alert("Dështoi gjenerimi i mësimit.");
    } finally {
        document.getElementById('loading-spinner').style.display = 'none';
        document.getElementById('generate-btn').disabled = false;
    }
}

function renderLesson(title, data) {
    showSection('lesson-view');
    document.getElementById('lesson-title').innerText = title;

    let content = data.content || "";
    let formattedContent = content
        .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
        .replace(/\n/g, '<br>')
        .replace(/\[FIGURE DESCRIPTION: (.*?)\]/g, '<div class="ai-figure-placeholder" style="background: rgba(74,144,226,0.1); border: 2px dashed var(--primary-color); padding: 20px; border-radius: 10px; text-align: center; margin: 20px 0;">🖼️ <em style="color: #666;">$1</em></div>');

    document.getElementById('lesson-content').innerHTML = formattedContent;
    startTimer(data.reading_time_minutes || 10);
}

function startTimer(minutes) {
    let time = Math.floor(minutes * 60);
    const timerElement = document.getElementById('lesson-timer');
    studyTimeSeconds = 0;
    clearInterval(timerInterval);
    timerInterval = setInterval(() => {
        const min = Math.floor(time / 60);
        const sec = time % 60;
        if (timerElement) timerElement.innerText = `${min}:${sec < 10 ? '0' : ''}${sec}`;
        if (time <= 0) clearInterval(timerInterval);
        time--;
        studyTimeSeconds++;
    }, 1000);
}

function finishLesson() {
    clearInterval(timerInterval);
    if (confirm("Mësimi përfundoi! A jeni gati të filloni ushtrimet interaktive?")) {
        startExercises();
    }
}

// --- Exercises Flow ---

function startExercises() {
    currentExerciseStep = 0;
    showSection('exercises');
    renderExerciseStep();
}

function renderExerciseStep() {
    const container = document.getElementById('exercise-container');
    const stepLabel = document.getElementById('current-step');
    const titleEl = document.getElementById('exercise-step-title');
    const actions = document.getElementById('exercise-actions');

    actions.style.display = 'none';
    stepLabel.innerText = currentExerciseStep + 1;
    container.innerHTML = "";

    switch (currentExerciseStep) {
        case 0:
            titleEl.innerText = "Hapi 1: Ploteso fjalite";
            renderSentenceBlanks(container);
            break;
        case 1:
            titleEl.innerText = "Hapi 2: Gjej Gabimet";
            renderSpotError(container);
            break;
        case 2:
            titleEl.innerText = "Hapi 3: Klasifikimi (Rrjetat)";
            renderInteractiveCircles(container);
            break;
        case 3:
            titleEl.innerText = "Hapi 4: Shpjegimi Juaj";
            renderSelfExplanation(container);
            break;
    }
}

// 1. Sentence Blanks (Integrated logic)
function renderSentenceBlanks(container) {
    const quiz = currentLessonData.quiz || [];
    let html = '<div class="sentence-container">';
    quiz.forEach((q, idx) => {
        const parts = q.question.split('____');
        html += `
            <div class="sentence-item">
                <span>${idx + 1}.</span>
                <span>${parts[0] || ""}</span>
                <div class="blank" data-expects="${q.correct_answer}" ondrop="dropBlank(event)" ondragover="allowDrop(event)">
                    <div class="ok-badge">Saktë! ✔</div>
                </div>
                <span>${parts[1] || ""}</span>
                <div class="options" style="margin-left: auto;">
                    ${q.options.map(opt => `<div class="chip" draggable="true" ondragstart="drag(event)" id="q1-opt-${Math.random()}" data-answer="${opt}">${opt}</div>`).join('')}
                </div>
            </div>`;
    });
    html += '</div>';
    container.innerHTML = html;
}

// 2. Interactive Circles (Drag & Drop)
function renderInteractiveCircles(container) {
    const data = currentLessonData.drag_drop;
    if (!data) return;

    let html = `
        <div style="display: flex; gap: 30px; flex-direction: column;">
            <div class="circle-container">
                ${data.categories.map(cat => `
                    <div class="circle drop-target" data-correct="${cat}" ondrop="dropCircle(event)" ondragover="allowDrop(event)">
                        <div class="label" style="font-weight: bold; margin-bottom: 15px;">${cat}</div>
                        <div class="ok-badge">OK ✔</div>
                    </div>
                `).join('')}
            </div>
            <div class="bank" style="display: flex; flex-wrap: wrap; gap: 10px; padding: 20px; background: rgba(0,0,0,0.05); border-radius: 15px;">
                ${data.items.map((it, idx) => `
                    <div class="chip" draggable="true" ondragstart="drag(event)" id="dd-${idx}" data-category="${it.category}">${it.text}</div>
                `).join('')}
            </div>
        </div>
    `;
    container.innerHTML = html;
}

// 3. Spot the Error
function renderSpotError(container) {
    const text = currentLessonData.spot_error || "";
    container.innerHTML = `
        <p style="margin-bottom: 1rem;">Klikoni mbi 2 fjalët që janë gabim sipas tekstit.</p>
        <div class="error-spot-text">
            ${text.split(' ').map(word => `<span class="error-word" onclick="toggleError(this)">${word}</span>`).join(' ')}
        </div>`;
}

function toggleError(el) {
    el.classList.toggle('selected-wrong');
    const selected = Array.from(document.querySelectorAll('.error-word.selected-wrong')).map(e => e.innerText.replace(/[.,!?;:]/g, '').toLowerCase());
    const solutions = currentLessonData.spot_error_solutions.map(s => s.toLowerCase());
    if (solutions.every(s => selected.includes(s))) {
        el.parentElement.classList.add('correct');
        document.getElementById('exercise-actions').style.display = 'block';
    }
}

// Drag & Drop Helpers
function allowDrop(ev) { ev.preventDefault(); ev.currentTarget.classList.add('dragover'); }
function drag(ev) { ev.dataTransfer.setData("text", ev.target.id); }

function dropBlank(ev) {
    ev.preventDefault();
    const zone = ev.currentTarget;
    zone.classList.remove('dragover');
    const id = ev.dataTransfer.getData("text");
    const dragged = document.getElementById(id);
    const selected = dragged.getAttribute('data-answer');
    const correct = zone.getAttribute('data-expects');

    if (selected === correct) {
        zone.innerHTML = selected + '<div class="ok-badge">Saktë! ✔</div>';
        zone.classList.add('correct');
        checkAutoProgress();
    } else {
        dragged.classList.add('wrong');
        setTimeout(() => dragged.classList.remove('wrong'), 500);
    }
}

function dropCircle(ev) {
    ev.preventDefault();
    const zone = ev.currentTarget;
    zone.classList.remove('dragover');
    const id = ev.dataTransfer.getData("text");
    const dragged = document.getElementById(id);
    const category = dragged.getAttribute('data-category');
    const correctCat = zone.getAttribute('data-correct');

    if (category === correctCat) {
        zone.appendChild(dragged);
        checkAutoProgress();
    } else {
        dragged.classList.add('wrong');
        setTimeout(() => dragged.classList.remove('wrong'), 500);
    }
}

function checkAutoProgress() {
    // Logic to show "Next" button when task is done
    const actions = document.getElementById('exercise-actions');
    if (currentExerciseStep === 0) {
        if (document.querySelectorAll('.blank.correct').length === currentLessonData.quiz.length) actions.style.display = 'block';
    } else if (currentExerciseStep === 2) {
        if (document.querySelectorAll('.bank .chip').length === 0) {
            document.querySelectorAll('.circle').forEach(c => c.classList.add('correct'));
            actions.style.display = 'block';
            launchConfetti();
        }
    }
}

function renderSelfExplanation(container) {
    const prompt = currentLessonData.self_explanation_prompt || "Shpjegoni konceptin...";
    container.innerHTML = `<textarea id="self-exp-input" class="input-field" style="min-height: 150px;" placeholder="${prompt}"></textarea>`;
    document.getElementById('exercise-actions').style.display = 'block';
    document.getElementById('next-step-btn').innerText = "Përfundo!";
}

function nextStep() {
    if (currentExerciseStep < 3) {
        currentExerciseStep++;
        renderExerciseStep();
    } else {
        finishEverything();
    }
}

async function finishEverything() {
    const minutes = Math.floor(studyTimeSeconds / 60) || 1;
    const subject = document.getElementById('lesson-subject').value;
    try {
        const response = await fetch('/api/record_progress', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ minutes, subject })
        });
        alert("Urime!");
        window.location.reload();
    } catch (e) { console.error(e); }
}

function launchConfetti() {
    const container = document.createElement('div');
    container.className = 'confetti-container';
    document.body.appendChild(container);
    for (let i = 0; i < 50; i++) {
        const p = document.createElement('div');
        p.className = 'chip';
        p.style.position = 'absolute';
        p.style.left = Math.random() * 100 + 'vw';
        p.style.top = '-20px';
        p.style.backgroundColor = ['#4a90e2', '#50e3c2', '#ff6b6b'][Math.floor(Math.random() * 3)];
        p.style.width = '10px';
        p.style.height = '10px';
        container.appendChild(p);
        p.animate([{ transform: 'translateY(0) rotate(0)' }, { transform: `translateY(100vh) rotate(${Math.random() * 360}deg)` }], { duration: 2000 + Math.random() * 3000, easing: 'linear' });
    }
    setTimeout(() => container.remove(), 5000);
}

// Toggle Section
function showSection(sectionId) {
    document.querySelectorAll('[id^="section-"]').forEach(el => el.style.display = 'none');
    const target = document.getElementById(`section-${sectionId}`);
    if (target) target.style.display = 'block';
}

// Chatbot and Stats
async function sendMessage() {
    const input = document.getElementById('chat-input');
    const text = input.value.trim();
    if (!text) return;

    appendMessage(text, 'user');
    input.value = '';

    try {
        const response = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: text, context: currentLessonContext })
        });
        const data = await response.json();
        appendMessage(data.reply || data.error, 'bot');
    } catch (e) {
        appendMessage("Gabim në server", 'bot');
    }
}

function appendMessage(text, sender) {
    const container = document.getElementById('chat-messages');
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${sender}`;
    msgDiv.innerText = text;
    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;
}

async function loadChart() {
    const canvas = document.getElementById('progressChart');
    if (!canvas) return;

    try {
        const response = await fetch('/api/stats');
        const data = await response.json();

        new Chart(canvas, {
            type: 'line',
            data: {
                labels: data.labels,
                datasets: [{
                    label: 'Minuta Studimi',
                    data: data.data,
                    borderColor: '#4a90e2',
                    backgroundColor: 'rgba(74, 144, 226, 0.1)',
                    tension: 0.4,
                    fill: true,
                    pointBackgroundColor: '#4a90e2'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                    y: { beginAtZero: true, grid: { display: false } },
                    x: { grid: { display: false } }
                }
            }
        });
    } catch (e) {
        console.error("Dështoi ngarkimi i grafikut", e);
    }
}

function toggleChat() {
    const chat = document.getElementById('chatbot-widget');
    chat.style.display = chat.style.display === 'none' ? 'flex' : 'none';
}

function startQuickLesson(subject) {
    showSection('new-lesson');
    document.getElementById('lesson-subject').value = subject;
}

let currentFontSize = 1.1;
function resizeFont(step) {
    currentFontSize += step;
    document.getElementById('lesson-content').style.fontSize = `${currentFontSize}rem`;
}
