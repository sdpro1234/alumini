from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime
import json

db = SQLAlchemy()

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationships
    activities = db.relationship('Activity', backref='user', lazy=True, cascade='all, delete-orphan')
    sessions = db.relationship('Session', backref='user', lazy=True, cascade='all, delete-orphan')
    rewards = db.relationship('Reward', backref='user', lazy=True, cascade='all, delete-orphan')
    
    # JSON fields for complex data
    available_questions = db.Column(db.Text, default='[]')  # Store as JSON
    used_questions = db.Column(db.Text, default='[]')  # Store as JSON
    weakness_patterns = db.Column(db.Text, default='[]')
    strength_patterns = db.Column(db.Text, default='[]')
    learning_pace = db.Column(db.String(50), default='moderate')
    
    def get_available_questions(self):
        return json.loads(self.available_questions) if self.available_questions else []
    
    def set_available_questions(self, questions):
        self.available_questions = json.dumps(questions)
    
    def get_used_questions(self):
        return json.loads(self.used_questions) if self.used_questions else []
    
    def set_used_questions(self, questions):
        self.used_questions = json.dumps(questions)

class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    activity_type = db.Column(db.String(50), nullable=False)  # Pattern Recognition, Picture-Word, etc.
    correct = db.Column(db.Integer, default=0)  # 1 for correct, 0 for incorrect
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    question_id = db.Column(db.String(100))  # To track unique questions
    time_taken = db.Column(db.Integer)  # Time taken in seconds

class Session(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    score = db.Column(db.Integer, default=0)
    total_questions = db.Column(db.Integer, default=0)
    accuracy = db.Column(db.Float, default=0.0)
    
    # Relationships
    session_activities = db.relationship('SessionActivity', backref='session', lazy=True, cascade='all, delete-orphan')

class SessionActivity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey('session.id'), nullable=False)
    activity_type = db.Column(db.String(50), nullable=False)
    question_data = db.Column(db.Text)  # Store question as JSON
    user_answer = db.Column(db.String(200))
    correct_answer = db.Column(db.String(200))
    is_correct = db.Column(db.Boolean, default=False)

class Reward(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    badge_name = db.Column(db.String(100), nullable=False)
    earned_date = db.Column(db.DateTime, default=datetime.utcnow)
    description = db.Column(db.String(200))