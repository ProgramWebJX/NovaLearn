from flask import Flask, render_template, redirect, url_for, flash, request, jsonify
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from models import db, User, DailyStudyStat, Lesson
import os
import json
from datetime import datetime, timezone
from dotenv import load_dotenv
import google.generativeai as genai
from google.api_core.exceptions import ResourceExhausted
from groq import Groq

load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev_secret_key')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///novalearn.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

# Configure Gemini
GENAI_API_KEY = (os.getenv('GEMINI_API_KEY') or "").strip()
if GENAI_API_KEY:
    genai.configure(api_key=GENAI_API_KEY)

# Configure Groq
GROQ_API_KEY = (os.getenv('GROQ_API_KEY') or "").strip()
groq_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

def call_ai_service(prompt, model_name="llama-3.3-70b-versatile"):
    """Heuristic logic to choose between Gemini and Groq."""
    if groq_client:
        try:
            completion = groq_client.chat.completions.create(
                model=model_name,
                messages=[{"role": "user", "content": prompt}],
                response_format={"type": "json_object"} if "JSON" in prompt else None
            )
            return completion.choices[0].message.content
        except Exception as e:
            print(f"Groq error: {e}")
            if "401" in str(e) or "Invalid API Key" in str(e):
                raise Exception("Groq API Key is invalid. Please check your .env file.")
    
    # Fallback to Gemini only if Groq is not configured or failed for non-auth reasons
    if GENAI_API_KEY:
        try:
            model = genai.GenerativeModel('gemini-2.0-flash')
            response = model.generate_content(prompt)
            return response.text
        except ResourceExhausted:
            print("Gemini rate limit hit.")
            raise
        except Exception as e:
            print(f"Gemini error: {e}")
            raise e
    
    raise Exception("No AI provider configured or all providers failed.")

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        user = User.query.filter_by(email=email).first()
        if user and check_password_hash(user.password_hash, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        flash('Invalid email or password', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Check if user exists
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'error')
            return redirect(url_for('register'))
            
        hashed_password = generate_password_hash(password, method='scrypt')
        new_user = User(name=name, email=email, password_hash=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        login_user(new_user)
        return redirect(url_for('onboarding'))
    return render_template('register.html')

@app.route('/onboarding', methods=['GET', 'POST'])
@login_required
def onboarding():
    if request.method == 'POST':
        current_user.age = request.form.get('age')
        current_user.grade_level = request.form.get('grade_level')
        current_user.preferred_learning_style = request.form.get('learning_style')
        current_user.weak_subjects = request.form.get('weak_subjects')
        db.session.commit()
        return redirect(url_for('payment'))
    return render_template('onboarding.html')

@app.route('/payment')
@login_required
def payment():
    return render_template('payment.html')

@app.route('/activate_trial')
@login_required
def activate_trial():
    # In a real app, verify payment/trial status here
    flash('Welcome! Your 30-day free trial has started.', 'success')
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
@login_required
def dashboard():
    recent_lessons = Lesson.query.filter_by(user_id=current_user.id).order_by(Lesson.created_at.desc()).limit(3).all()
    return render_template('dashboard.html', user=current_user, recent_lessons=recent_lessons)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('index'))

# -- Lesson Generation --
@app.route('/generate_lesson', methods=['POST'])
@login_required
def generate_lesson():
    data = request.json
    topic = data.get('topic')
    subject = data.get('subject')
    
    if not topic or not subject:
        return jsonify({'error': 'Missing topic or subject'}), 400

    # MVP Check for API Key
    if not GENAI_API_KEY and not GROQ_API_KEY:
        return jsonify({'error': 'AI Service not configured'}), 503

    try:
        style = current_user.preferred_learning_style or "Both"
        
        final_prompt = f"""
        Act as a school teacher explaining clearly the topic '{topic}' in the subject '{subject}'. 
        Explain in a structured, academic but simple way for a student who understands better with {style}.
        
        Adaptation rules:
        - If TEXT: detailed written explanation.
        - If IMAGES: structured explanation with detailed [FIGURE DESCRIPTION: ...] tags where images should be.
        - If BOTH: combine both styles.
        
        IMPORTANT: Use the tag [FIGURE DESCRIPTION: ...] to describe a diagram or image that would help explain the concept.
        
        Return ONLY a JSON object (no markdown, no extra text) with these keys:
        1. 'content': The structured lesson text in Albanian.
        2. 'reading_time_minutes': Estimated time to read (suggest 5-15).
        3. 'quiz': Array of 3 objects {{"question": "Albanian question", "options": ["Option 1", "Option 2", "Option 3", "Option 4"], "correct_answer": "Exact correct option string"}}.
        4. 'spot_error': A short paragraph (3-4 sentences in Albanian) containing exactly 2 factual or spelling errors.
        5. 'spot_error_solutions': Array containing the exactly 2 incorrect words used in 'spot_error'.
        6. 'drag_drop': {{ "categories": ["Category 1", "Category 2"], "items": [ {{"text": "Item", "category": "Category 1"}}, ... total 6 items ] }}.
        7. 'self_explanation_prompt': A reflective question in Albanian asking the student to explain a core concept.
        """
        
        text_response = call_ai_service(final_prompt)
        
        if "```json" in text_response:
            text_response = text_response.split("```json")[1].split("```")[0].strip()
        elif "```" in text_response:
            text_response = text_response.split("```")[1].split("```")[0].strip()
            
        lesson_data = json.loads(text_response)
        
        # Save to Database
        new_lesson = Lesson(
            topic=topic,
            subject=subject,
            content=json.dumps(lesson_data),
            user_id=current_user.id
        )
        db.session.add(new_lesson)
        db.session.commit()
        
        return jsonify(lesson_data) 

    except ResourceExhausted:
        # Fallback for demo purposes
        fallback_content = f"""
        ## {topic} (High Traffic Mode)
        
        **Note:** The AI is currently experiencing high traffic. Here is a simplified lesson.
        
        {topic} is a fascinating topic in {subject}. 
        
        ### Key Concepts:
        1. **Concept 1**: The main idea of {topic}.
        2. **Concept 2**: How it relates to {subject}.
        3. **Concept 3**: Why it matters.
        
        *(Please try again in a few minutes for the full AI experience)*
        """
        return jsonify({'content': fallback_content, 'reading_time_minutes': 5})
    except Exception as e:
        print(f"Error generating lesson: {str(e)}")
        return jsonify({'error': str(e)}), 500

    except ResourceExhausted:
        # Fallback for demo purposes
        fallback_content = f"""
        ## {topic} (High Traffic Mode)
        
        **Note:** The AI is currently experiencing high traffic. Here is a simplified lesson.
        
        {topic} is a fascinating topic in {subject}. 
        
        ### Key Concepts:
        1. **Concept 1**: The main idea of {topic}.
        2. **Concept 2**: How it relates to {subject}.
        3. **Concept 3**: Why it matters.
        
        *(Please try again in a few minutes for the full AI experience)*
        """
        return jsonify({'content': fallback_content})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

# -- Chatbot API --
@app.route('/api/chat', methods=['POST'])
@login_required
def chat_api():
    data = request.json
    user_msg = data.get('message')
    context = data.get('context')
    
    if not user_msg:
        return jsonify({'error': 'No message'}), 400
        
    try:
        prompt = f"""
        Context: The student is learning this lesson: "{context[:1000]}..."
        
        User Question: "{user_msg}"
        
        Answer the question relevant to the lesson context in Albanian. Keep it encouraging and short.
        """
        reply = call_ai_service(prompt, model_name="llama3-8b-8192")
        return jsonify({'reply': reply})
    except ResourceExhausted:
        return jsonify({'reply': "Më vjen keq, por Gemini ka arritur limitin. Ju lutem kontrolloni çelësin Groq në .env për shërbim më të shpejtë!"})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/record_progress', methods=['POST'])
@login_required
def record_progress():
    data = request.json
    minutes = data.get('minutes', 0)
    subject = data.get('subject', 'General')
    
    # Update User Total
    current_user.total_study_time += minutes
    
    # Update Daily Stats
    today = datetime.now(timezone.utc).date()
    stat = DailyStudyStat.query.filter_by(user_id=current_user.id, date=today).first()
    
    if stat:
        stat.study_time += minutes
        if subject not in str(stat.subjects_studied):
            stat.subjects_studied = f"{stat.subjects_studied}, {subject}" if stat.subjects_studied else subject
    else:
        stat = DailyStudyStat(user_id=current_user.id, date=today, study_time=minutes, subjects_studied=subject)
        db.session.add(stat)
    
    db.session.commit()
    return jsonify({'success': True, 'total_time': current_user.total_study_time})

@app.route('/api/stats', methods=['GET'])
@login_required
def get_stats():
    # Get last 7 days stats
    stats = DailyStudyStat.query.filter_by(user_id=current_user.id).order_by(DailyStudyStat.date.asc()).limit(7).all()
    
    labels = [s.date.strftime('%a') for s in stats]
    data = [s.study_time for s in stats]
    
    return jsonify({'labels': labels, 'data': data})

@app.route('/my_lessons')
@login_required
def my_lessons():
    lessons = Lesson.query.filter_by(user_id=current_user.id).order_by(Lesson.created_at.desc()).all()
    return render_template('my_lessons.html', lessons=lessons)

@app.route('/lesson/<int:lesson_id>')
@login_required
def view_lesson(lesson_id):
    lesson = Lesson.query.get_or_404(lesson_id)
    if lesson.user_id != current_user.id:
        return redirect(url_for('dashboard'))
    return render_template('view_lesson.html', lesson=lesson)

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
