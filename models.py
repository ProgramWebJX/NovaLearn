from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    
    # Profile & Preference Fields
    age = db.Column(db.Integer, nullable=True)
    grade_level = db.Column(db.String(50), nullable=True)
    preferred_learning_style = db.Column(db.String(50), nullable=True) # Text, Images, Both
    weak_subjects = db.Column(db.String(200), nullable=True) # Checkbox/Comma-separated
    
    # Stats
    total_study_time = db.Column(db.Integer, default=0) # In minutes
    
    # Relationships
    daily_stats = db.relationship('DailyStudyStat', backref='user', lazy=True)

class DailyStudyStat(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    date = db.Column(db.Date, nullable=False, default=datetime.utcnow().date)
    study_time = db.Column(db.Integer, default=0) # Minutes studied today
    subjects_studied = db.Column(db.String(200), nullable=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

class Lesson(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    topic = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(100), nullable=False)
    content = db.Column(db.Text, nullable=False) # JSON or specific format
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
