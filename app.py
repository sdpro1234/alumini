from flask import Flask, render_template, redirect, url_for, flash, request, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import random
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import io
import base64
import json
from collections import Counter
import hashlib

from models import db, User, Activity, Session, SessionActivity, Reward
from forms import RegistrationForm, LoginForm, ActivitySelectionForm

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your-secret-key-here-change-in-production'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message = 'Please log in to access this page.'

# -----------------------------
# Symbols, Pictures & Words
# -----------------------------
symbols = ["▲", "▼", "●", "○", "■", "□", "◆", "★", "✚", "⬟"]
pictures = ["🐶", "🐱", "🐄", "🐦", "🦁", "🐸", "🐧", "🐘", "🦒", "🐬"]
words = ["Dog", "Cat", "Cow", "Bird", "Lion", "Frog", "Penguin", "Elephant", "Giraffe", "Dolphin"]
activities_list = ["Pattern Recognition", "Picture-Word", "Sequence Recall", "Daily Routine"]

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# -----------------------------
# Database initialization function
# -----------------------------
def init_db():
    """Initialize the database and create tables if they don't exist"""
    with app.app_context():
        db.create_all()
        print("Database initialized successfully!")

# -----------------------------
# Generate unique question ID
# -----------------------------
def generate_question_id(question_data):
    """Generate unique hash for each question"""
    question_str = str(question_data)
    return hashlib.md5(question_str.encode()).hexdigest()

# -----------------------------
# Create all possible unique questions
# -----------------------------
def create_all_unique_questions():
    """Create every possible unique question"""
    all_questions = []
    
    # Pattern Recognition - All combinations
    for base in symbols[:6]:
        for middle in symbols[:6]:
            if base != middle:
                question = {
                    "type": "Pattern Recognition",
                    "sequence": [base, middle, base],
                    "correct": base,
                    "question_text": "Complete the pattern:",
                    "difficulty": "medium"
                }
                # Generate options
                options = list(set(symbols[:6]) - {base})
                if len(options) >= 3:
                    options = random.sample(list(options), 3)
                else:
                    options = random.sample(symbols[:6], 3)
                if base not in options:
                    options[random.randint(0, 2)] = base
                random.shuffle(options)
                question["options"] = options
                question["id"] = generate_question_id(question)
                all_questions.append(question)
    
    # Picture-Word - All combinations
    for idx, (pic, word) in enumerate(zip(pictures, words)):
        other_words = [w for i, w in enumerate(words) if i != idx]
        options = random.sample(other_words, min(3, len(other_words))) + [word]
        random.shuffle(options)
        question = {
            "id": f"pic_word_{idx}_{word}",
            "type": "Picture-Word",
            "picture": pic,
            "correct": word,
            "question_text": "What is this animal?",
            "options": options,
            "difficulty": "easy"
        }
        all_questions.append(question)
    
    # Sequence Recall - All possible sequences
    for i in range(50):
        seq = random.choices(symbols[:6], k=4)
        correct = seq[-1]
        options = list(set(symbols[:6]) - {correct})
        if len(options) >= 3:
            options = random.sample(list(options), 3)
        else:
            options = random.sample(symbols[:6], 3)
        if correct not in options:
            options[random.randint(0, 2)] = correct
        
        question = {
            "type": "Sequence Recall",
            "sequence": seq[:-1],
            "correct": correct,
            "question_text": "What comes next?",
            "options": options,
            "difficulty": "hard"
        }
        question["id"] = generate_question_id(question)
        all_questions.append(question)
    
    # Daily Routine - All tasks in different scenarios
    scenarios = [
        ("morning", ["Wake up", "Brush Teeth", "Eat Breakfast", "Get Dressed"]),
        ("school", ["Pack Bag", "Go to School", "Attend Class", "Eat Lunch"]),
        ("evening", ["Do Homework", "Play Outside", "Have Dinner", "Take Bath"]),
        ("bedtime", ["Read Book", "Brush Teeth", "Wear Pajamas", "Go to Sleep"])
    ]
    
    for scenario, tasks in scenarios:
        for correct in tasks:
            other_tasks = [t for t in tasks if t != correct]
            options = random.sample(other_tasks, min(3, len(other_tasks))) + [correct]
            random.shuffle(options)
            question = {
                "id": f"routine_{scenario}_{correct}",
                "type": "Daily Routine",
                "scenario": scenario,
                "correct": correct,
                "question_text": f"In the {scenario}, what should you do first?",
                "options": options,
                "difficulty": "easy"
            }
            all_questions.append(question)
    
    # Remove duplicates based on ID
    unique_questions = []
    seen_ids = set()
    for q in all_questions:
        if q["id"] not in seen_ids:
            seen_ids.add(q["id"])
            unique_questions.append(q)
    
    return unique_questions

# -----------------------------
# Initialize new user with questions
# -----------------------------
def initialize_user_questions(user):
    """Initialize a new user with all unique questions"""
    all_questions = create_all_unique_questions()
    user.set_available_questions(all_questions)
    user.set_used_questions([])
    db.session.commit()

# -----------------------------
# Get unique questions for session (NO REPETITION)
# -----------------------------
def get_session_questions(user, num_questions=20):
    """Get unique questions that haven't been used before"""
    
    available = user.get_available_questions()
    
    if len(available) < num_questions:
        # Reset: move all used questions back to available
        used = user.get_used_questions()
        available = used + available
        user.set_available_questions(available)
        user.set_used_questions([])
        db.session.commit()
        flash("You've seen all questions! Starting fresh with new combinations.", "info")
    
    # Select random questions from available pool
    selected = random.sample(available, min(num_questions, len(available)))
    
    # Move selected questions to used
    available = [q for q in available if q not in selected]
    used = user.get_used_questions()
    used.extend(selected)
    
    user.set_available_questions(available)
    user.set_used_questions(used)
    db.session.commit()
    
    return selected

# -----------------------------
# AI Suggestion Engine
# -----------------------------
def get_ai_suggestions(user_id):
    suggestions = []
    activities = Activity.query.filter_by(user_id=user_id).all()
    
    if not activities:
        return ["Start your first activity to get personalized suggestions!"]
    
    # Analyze performance by activity type
    activity_scores = {}
    for act_type in activities_list:
        act_activities = [a for a in activities if a.activity_type == act_type]
        if act_activities:
            correct = sum(1 for a in act_activities if a.correct == 1)
            total = len(act_activities)
            accuracy = (correct / total) * 100
            activity_scores[act_type] = accuracy
    
    # Find weakest and strongest areas
    if activity_scores:
        weakest = min(activity_scores, key=activity_scores.get)
        strongest = max(activity_scores, key=activity_scores.get)
        
        if activity_scores[weakest] < 50:
            suggestions.append(f"🎯 Focus on {weakest} - you're doing great, but let's practice more!")
        
        if activity_scores[strongest] > 80:
            suggestions.append(f"⭐ You're excellent at {strongest}! Ready for harder questions?")
    
    # Overall progress
    total_activities = len(activities)
    if total_activities > 0:
        total_correct = sum(1 for a in activities if a.correct == 1)
        overall = (total_correct / total_activities) * 100
        
        if overall > 75:
            suggestions.append("🚀 Amazing progress! You're learning super fast!")
        elif overall > 50:
            suggestions.append("🌱 Good progress! Keep up the great work!")
        else:
            suggestions.append("💪 Every question makes you smarter! Keep going!")
    
    # Session progress
    sessions = Session.query.filter_by(user_id=user_id).order_by(Session.date).all()
    if len(sessions) >= 3:
        recent_scores = [s.score for s in sessions[-3:]]
        if recent_scores[-1] > recent_scores[0]:
            suggestions.append("📈 You're improving with each session! Fantastic!")
        elif recent_scores[-1] < recent_scores[0]:
            suggestions.append("🎯 Let's take a deep breath and try again. You can do it!")
    
    return suggestions[:3]

# -----------------------------
# Predict weak activity
# -----------------------------
def predict_weak_activity(user_id):
    activities = Activity.query.filter_by(user_id=user_id).all()
    performances = []
    
    for act_type in activities_list:
        act_activities = [a for a in activities if a.activity_type == act_type]
        if act_activities:
            recent = act_activities[-5:] if len(act_activities) >= 5 else act_activities
            perf = sum(1 for a in recent if a.correct == 1) / len(recent) if recent else 0
        else:
            perf = 0
        performances.append((act_type, perf))
    
    if performances:
        return min(performances, key=lambda x: x[1])[0]
    return random.choice(activities_list)

# -----------------------------
# Generate performance chart
# -----------------------------
def generate_performance_chart(user_id):
    activities = Activity.query.filter_by(user_id=user_id).all()
    
    if not activities:
        return None
    
    # Calculate accuracy by activity type
    activity_acc = {}
    for act_type in activities_list:
        act_activities = [a for a in activities if a.activity_type == act_type]
        if act_activities:
            correct = sum(1 for a in act_activities if a.correct == 1)
            total = len(act_activities)
            activity_acc[act_type] = (correct / total) * 100
        else:
            activity_acc[act_type] = 0
    
    # Create chart
    fig, ax = plt.subplots(figsize=(10, 5))
    activities_names = list(activity_acc.keys())
    accuracies = list(activity_acc.values())
    
    colors = ['#2ecc71' if acc >= 70 else '#f1c40f' if acc >= 50 else '#e74c3c' for acc in accuracies]
    bars = ax.bar(activities_names, accuracies, color=colors)
    ax.set_ylabel('Accuracy (%)')
    ax.set_ylim([0, 100])
    ax.set_title('Performance by Activity Type')
    
    for bar, acc in zip(bars, accuracies):
        height = bar.get_height()
        ax.text(bar.get_x() + bar.get_width()/2., height, f'{acc:.1f}%', 
                ha='center', va='bottom')
    
    # Convert plot to base64
    img = io.BytesIO()
    plt.tight_layout()
    plt.savefig(img, format='png', dpi=100)
    img.seek(0)
    plot_url = base64.b64encode(img.getvalue()).decode()
    plt.close()
    
    return plot_url

# -----------------------------
# Generate progress chart
# -----------------------------
def generate_progress_chart(user_id):
    sessions = Session.query.filter_by(user_id=user_id).order_by(Session.date).all()
    
    if len(sessions) < 2:
        return None
    
    # Create chart
    fig, ax = plt.subplots(figsize=(10, 5))
    session_nums = range(1, len(sessions) + 1)
    scores = [s.score for s in sessions]
    
    ax.plot(session_nums, scores, marker='o', linewidth=2, markersize=8, color='#3498db')
    ax.set_xlabel('Session')
    ax.set_ylabel('Score')
    ax.set_title('Progress Over Time')
    ax.grid(True, alpha=0.3)
    
    # Convert plot to base64
    img = io.BytesIO()
    plt.tight_layout()
    plt.savefig(img, format='png', dpi=100)
    img.seek(0)
    plot_url = base64.b64encode(img.getvalue()).decode()
    plt.close()
    
    return plot_url

# -----------------------------
# Check and award badges
# -----------------------------
def check_and_award_badges(user_id):
    user = User.query.get(user_id)
    activities = Activity.query.filter_by(user_id=user_id).all()
    total_correct = sum(1 for a in activities if a.correct == 1)
    
    badges_earned = []
    
    # Check for milestone badges
    if total_correct >= 50:
        badge = Reward.query.filter_by(user_id=user_id, badge_name="Platinum Champion").first()
        if not badge:
            badge = Reward(
                user_id=user_id,
                badge_name="Platinum Champion",
                description="🏆 Incredible Dedication - 50+ Correct Answers!"
            )
            db.session.add(badge)
            badges_earned.append("Platinum Champion")
    elif total_correct >= 30:
        badge = Reward.query.filter_by(user_id=user_id, badge_name="Gold Star").first()
        if not badge:
            badge = Reward(
                user_id=user_id,
                badge_name="Gold Star",
                description="🥇 Amazing Progress - 30+ Correct Answers!"
            )
            db.session.add(badge)
            badges_earned.append("Gold Star")
    elif total_correct >= 20:
        badge = Reward.query.filter_by(user_id=user_id, badge_name="Silver Star").first()
        if not badge:
            badge = Reward(
                user_id=user_id,
                badge_name="Silver Star",
                description="🥈 Great Effort - 20+ Correct Answers!"
            )
            db.session.add(badge)
            badges_earned.append("Silver Star")
    elif total_correct >= 10:
        badge = Reward.query.filter_by(user_id=user_id, badge_name="Bronze Star").first()
        if not badge:
            badge = Reward(
                user_id=user_id,
                badge_name="Bronze Star",
                description="🥉 Good Start - 10+ Correct Answers!"
            )
            db.session.add(badge)
            badges_earned.append("Bronze Star")
    
    # Check for activity mastery badges
    for act_type in activities_list:
        act_activities = [a for a in activities if a.activity_type == act_type]
        act_correct = sum(1 for a in act_activities if a.correct == 1)
        
        if act_correct >= 15:
            badge_name = f"{act_type} Master"
            badge = Reward.query.filter_by(user_id=user_id, badge_name=badge_name).first()
            if not badge:
                badge = Reward(
                    user_id=user_id,
                    badge_name=badge_name,
                    description=f"👑 {act_type} Master - You've conquered this!"
                )
                db.session.add(badge)
                badges_earned.append(badge_name)
        elif act_correct >= 8:
            badge_name = f"{act_type} Learner"
            badge = Reward.query.filter_by(user_id=user_id, badge_name=badge_name).first()
            if not badge:
                badge = Reward(
                    user_id=user_id,
                    badge_name=badge_name,
                    description=f"⭐ {act_type} Learner - Making great progress!"
                )
                db.session.add(badge)
                badges_earned.append(badge_name)
    
    db.session.commit()
    return badges_earned

# -----------------------------
# Routes
# -----------------------------
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('activities'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('activities'))
    
    form = RegistrationForm()
    if form.validate_on_submit():
        hashed_password = generate_password_hash(form.password.data)
        user = User(
            username=form.username.data,
            email=form.email.data,
            password_hash=hashed_password
        )
        db.session.add(user)
        db.session.commit()
        
        # Initialize user with questions
        initialize_user_questions(user)
        
        flash('Your account has been created! You can now log in.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('activities'))
    
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and check_password_hash(user.password_hash, form.password.data):
            login_user(user)
            next_page = request.args.get('next')
            flash('Login successful!', 'success')
            return redirect(next_page) if next_page else redirect(url_for('activities'))
        else:
            flash('Login unsuccessful. Please check username and password.', 'danger')
    
    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/activities', methods=['GET', 'POST'])
@login_required
def activities():
    form = ActivitySelectionForm()
    
    if form.validate_on_submit():
        session['activity_type'] = form.activity_type.data
        session['num_questions'] = int(form.num_questions.data)
        return redirect(url_for('start_activity'))
    
    # Get stats for display
    total_questions = Activity.query.filter_by(user_id=current_user.id).count()
    available_questions = len(current_user.get_available_questions())
    
    return render_template('activities.html', 
                         form=form, 
                         total_questions=total_questions,
                         available_questions=available_questions)

@app.route('/start-activity')
@login_required
def start_activity():
    if 'activity_type' not in session or 'num_questions' not in session:
        return redirect(url_for('activities'))
    
    activity_type = session['activity_type']
    num_questions = session['num_questions']
    
    # Get questions for this session
    questions = get_session_questions(current_user, num_questions)
    
    if not questions:
        flash('No questions available. Please try again.', 'warning')
        return redirect(url_for('activities'))
    
    # Create new session record
    db_session = Session(
        user_id=current_user.id,
        total_questions=num_questions
    )
    db.session.add(db_session)
    db.session.commit()
    
    # Store session info
    session['current_session_id'] = db_session.id
    session['session_questions'] = questions
    session['current_question'] = 0
    session['session_score'] = 0
    session['session_start'] = datetime.utcnow().isoformat()
    
    return redirect(url_for('do_activity'))

@app.route('/do-activity', methods=['GET', 'POST'])
@login_required
def do_activity():
    if 'session_questions' not in session or 'current_question' not in session:
        return redirect(url_for('activities'))
    
    questions = session['session_questions']
    current_idx = session['current_question']
    
    if current_idx >= len(questions):
        return redirect(url_for('activity_results'))
    
    question = questions[current_idx]
    
    if request.method == 'POST':
        answer = request.form.get('answer')
        time_taken = int(request.form.get('time_taken', 0))
        
        if answer:
            is_correct = (answer == question['correct'])
            
            # Record activity
            activity = Activity(
                user_id=current_user.id,
                activity_type=question['type'],
                correct=1 if is_correct else 0,
                question_id=question['id'],
                time_taken=time_taken
            )
            db.session.add(activity)
            
            # Record session activity
            session_activity = SessionActivity(
                session_id=session['current_session_id'],
                activity_type=question['type'],
                question_data=json.dumps(question),
                user_answer=answer,
                correct_answer=question['correct'],
                is_correct=is_correct
            )
            db.session.add(session_activity)
            db.session.commit()
            
            if is_correct:
                session['session_score'] = session.get('session_score', 0) + 1
                flash('✅ Correct! Great job!', 'success')
            else:
                flash(f'❌ The correct answer was: {question["correct"]}', 'error')
            
            # Move to next question
            session['current_question'] = current_idx + 1
            
            return redirect(url_for('do_activity'))
    
    # Generate hint
    hints = {
        "Pattern Recognition": [
            "Look at the first symbol - it matches the missing one!",
            "The pattern goes: first, middle, then back to first.",
            "What symbol did you see at the beginning?"
        ],
        "Picture-Word": [
            "Look at the animal's features carefully.",
            "Think about where this animal lives.",
            "What sound does this animal make?"
        ],
        "Sequence Recall": [
            "Try to remember the order step by step.",
            "What was the last symbol you saw?",
            "Close your eyes and picture the sequence."
        ],
        "Daily Routine": [
            "What do you usually do first at home?",
            "Think about your daily schedule.",
            "Some things come before others in a routine."
        ]
    }
    
    hint = random.choice(hints.get(question['type'], ["Take your time! You can do it!"]))
    
    progress = (current_idx / len(questions)) * 100
    
    return render_template('activity.html',
                         question=question,
                         current_q=current_idx + 1,
                         total_q=len(questions),
                         progress=progress,
                         hint=hint)

@app.route('/activity-results')
@login_required
def activity_results():
    if 'session_score' not in session or 'session_questions' not in session:
        return redirect(url_for('activities'))
    
    score = session['session_score']
    total = len(session['session_questions'])
    accuracy = (score / total) * 100 if total > 0 else 0
    
    # Update session record
    db_session = Session.query.get(session['current_session_id'])
    if db_session:
        db_session.score = score
        db_session.accuracy = accuracy
        db_session.date = datetime.utcnow()
        db.session.commit()
    
    # Check for new badges
    new_badges = check_and_award_badges(current_user.id)
    
    # Get suggestions
    suggestions = get_ai_suggestions(current_user.id)
    
    # Get recent badges
    recent_badges = Reward.query.filter_by(user_id=current_user.id)\
                               .order_by(Reward.earned_date.desc())\
                               .limit(5).all()
    
    session_data = {
        'score': score,
        'total': total,
        'accuracy': accuracy,
        'suggestions': suggestions,
        'new_badges': new_badges,
        'recent_badges': recent_badges
    }
    
    # Clear activity session
    for key in ['session_questions', 'current_question', 'session_score', 
                'current_session_id', 'activity_type', 'num_questions']:
        session.pop(key, None)
    
    return render_template('results.html', **session_data)

@app.route('/dashboard')
@login_required
def dashboard():
    # Get user stats
    total_activities = Activity.query.filter_by(user_id=current_user.id).count()
    total_correct = Activity.query.filter_by(user_id=current_user.id, correct=1).count()
    overall_accuracy = (total_correct / total_activities * 100) if total_activities > 0 else 0
    
    # Get session stats
    sessions = Session.query.filter_by(user_id=current_user.id).order_by(Session.date.desc()).all()
    total_sessions = len(sessions)
    avg_session_score = sum(s.score for s in sessions) / total_sessions if total_sessions > 0 else 0
    
    # Get activity breakdown
    activity_stats = {}
    for act_type in activities_list:
        acts = Activity.query.filter_by(user_id=current_user.id, activity_type=act_type).all()
        if acts:
            correct = sum(1 for a in acts if a.correct == 1)
            total = len(acts)
            accuracy = (correct / total) * 100
        else:
            accuracy = 0
        activity_stats[act_type] = accuracy
    
    # Get badges
    badges = Reward.query.filter_by(user_id=current_user.id).order_by(Reward.earned_date.desc()).all()
    
    # Generate charts
    performance_chart = generate_performance_chart(current_user.id)
    progress_chart = generate_progress_chart(current_user.id)
    
    # Get suggestions
    suggestions = get_ai_suggestions(current_user.id)
    
    # Predict weak activity
    weak_activity = predict_weak_activity(current_user.id)
    
    # Get recent activities
    recent_activities = Activity.query.filter_by(user_id=current_user.id)\
                                     .order_by(Activity.timestamp.desc())\
                                     .limit(10).all()
    
    return render_template('dashboard.html',
                         total_activities=total_activities,
                         total_correct=total_correct,
                         overall_accuracy=overall_accuracy,
                         total_sessions=total_sessions,
                         avg_session_score=avg_session_score,
                         activity_stats=activity_stats,
                         badges=badges,
                         performance_chart=performance_chart,
                         progress_chart=progress_chart,
                         suggestions=suggestions,
                         weak_activity=weak_activity,
                         recent_activities=recent_activities,
                         activities_list=activities_list)

@app.route('/profile')
@login_required
def profile():
    # Get user stats
    total_activities = Activity.query.filter_by(user_id=current_user.id).count()
    available_questions = len(current_user.get_available_questions())
    used_questions = len(current_user.get_used_questions())
    
    # Get badges
    badges = Reward.query.filter_by(user_id=current_user.id).order_by(Reward.earned_date.desc()).all()
    
    # Get activity history by type
    activity_history = {}
    for act_type in activities_list:
        count = Activity.query.filter_by(user_id=current_user.id, activity_type=act_type).count()
        correct = Activity.query.filter_by(user_id=current_user.id, activity_type=act_type, correct=1).count()
        activity_history[act_type] = {
            'total': count,
            'correct': correct,
            'accuracy': (correct / count * 100) if count > 0 else 0
        }
    
    return render_template('profile.html',
                         user=current_user,
                         total_activities=total_activities,
                         available_questions=available_questions,
                         used_questions=used_questions,
                         badges=badges,
                         activity_history=activity_history)

@app.route('/reset-questions')
@login_required
def reset_questions():
    """Reset questions for the current user"""
    initialize_user_questions(current_user)
    flash('Questions have been reset! You can now see all questions again.', 'success')
    return redirect(url_for('profile'))

# -----------------------------
# Run the application
# -----------------------------
if __name__ == '__main__':
    # Initialize the database before running the app
    with app.app_context():
        db.create_all()
        print("Database tables created successfully!")
    
    app.run(debug=True)