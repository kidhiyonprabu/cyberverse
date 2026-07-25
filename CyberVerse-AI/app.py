from flask import Flask, render_template, request, redirect, url_for, session, flash, send_file
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os
import random
from dotenv import load_dotenv
from config import Config
from ai.mentor import query_mentor
from simulator.password_utils import estimate_crack_time
from soc.alerts import sample_alerts

load_dotenv()

try:
    from fpdf import FPDF
    PDF_AVAILABLE = True
except ImportError:
    FPDF = None
    PDF_AVAILABLE = False

LEARNING_RESOURCES = {
    'videos': [
        {
            'title': 'Phishing Awareness Basics',
            'embed_url': 'https://www.youtube.com/embed/bqO62WgEW2E',
            'watch_url': 'https://www.youtube.com/watch?v=bqO62WgEW2E'
        },
        {
            'title': 'SOC Analyst Skills Explained',
            'embed_url': 'https://www.youtube.com/embed/GhKqy2T8NcM',
            'watch_url': 'https://www.youtube.com/watch?v=GhKqy2T8NcM'
        },
        {
            'title': 'Ransomware Response for Beginners',
            'embed_url': 'https://www.youtube.com/embed/0tuRzpR2mYw',
            'watch_url': 'https://www.youtube.com/watch?v=0tuRzpR2mYw'
        }
    ],
    'books': [
        {
            'title': 'Cybersecurity for Beginners',
            'author': 'Raef Meeuwisse',
            'link': 'https://www.amazon.com/Cybersecurity-Beginners-Practical-Step-Step/dp/1119641002'
        },
        {
            'title': 'The Hacker Playbook 2',
            'author': 'Peter Kim',
            'link': 'https://www.amazon.com/Hacker-Playbook-Practical-Penetration-Testing/dp/1512214566'
        },
        {
            'title': 'Blue Team Handbook: Incident Response Edition',
            'author': 'Don Murdoch',
            'link': 'https://www.amazon.com/Blue-Team-Handbook-Incident-Response/dp/0992835903'
        }
    ],
    'lessons': [
        {'title': 'Spot a phishing email', 'summary': 'Look for misspelled domains, urgent requests, and mismatched senders.'},
        {'title': 'Detect fake websites', 'summary': 'Always verify the URL, check SSL details, and avoid unknown login pages.'},
        {'title': 'Secure password habits', 'summary': 'Use long passphrases, unique passwords, and a password manager.'}
    ]
}

QUIZ_QUESTIONS = {
    'Beginner': [
        {'question': 'What is phishing?', 'options': ['A network protocol', 'A scam email', 'A type of malware'], 'answer': 'A scam email'},
        {'question': 'Should you click on links from unknown senders?', 'options': ['Yes', 'No'], 'answer': 'No'}
    ],
    'Intermediate': [
        {'question': 'What indicates a fake website?', 'options': ['Correct branding', 'Misspelled URL', 'HTTPS'], 'answer': 'Misspelled URL'},
        {'question': 'Best response to a suspicious USB drive?', 'options': ['Open it', 'Scan it', 'Ignore it'], 'answer': 'Scan it'}
    ],
    'Advanced': [
        {'question': 'A ransomware response should include:', 'options': ['Restore backup', 'Pay ransom immediately', 'Share credential'], 'answer': 'Restore backup'},
        {'question': 'SOC analysts monitor:', 'options': ['Threat alerts', 'Movie reviews', 'Weather'], 'answer': 'Threat alerts'}
    ]
}

app = Flask(__name__)
app.config.from_object(Config)

db = SQLAlchemy(app)

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    xp = db.Column(db.Integer, default=0)
    level = db.Column(db.Integer, default=1)
    badges = db.Column(db.String(200), default='')

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Score(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    mission = db.Column(db.String(80), nullable=False)
    score = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class OfficeRoom(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(300), default='')
    compromised = db.Column(db.Boolean, default=False)


class Mission(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    slug = db.Column(db.String(120), unique=True, nullable=False)
    difficulty = db.Column(db.String(20), default='Beginner')


class Badge(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(200), default='')
    xp_threshold = db.Column(db.Integer, default=0)


def award_badges(user):
    if not user:
        return []
    current_badges = [badge.strip() for badge in (user.badges or '').split(',') if badge.strip()]
    new_awards = []
    for badge in Badge.query.order_by(Badge.xp_threshold):
        if user.xp >= badge.xp_threshold and badge.name not in current_badges:
            current_badges.append(badge.name)
            new_awards.append(badge.name)
    user.badges = ', '.join(current_badges)
    if new_awards:
        db.session.add(user)
    return new_awards


class Report(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    mission = db.Column(db.String(120), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

with app.app_context():
    db.create_all()
    # Seed default admin user for demo mode. Use ADMIN_PASSWORD to override.
    if not User.query.filter_by(username='admin').first():
        admin_password = os.environ.get('ADMIN_PASSWORD', 'admin')
        admin_email = os.environ.get('ADMIN_EMAIL', 'admin@example.com')
        admin = User(username='admin', email=admin_email)
        admin.set_password(admin_password)
        admin.xp = 1000
        db.session.add(admin)
        db.session.commit()
    # Seed a few rooms for the Cyber Twin Office if none exist
    if OfficeRoom.query.count() == 0:
        rooms = [
            OfficeRoom(name='Reception', description='Front desk and visitor area'),
            OfficeRoom(name='Finance', description='Handles payroll and invoices'),
            OfficeRoom(name='HR', description='Employee records and onboarding'),
            OfficeRoom(name='Server Room', description='Critical infrastructure'),
            OfficeRoom(name='IT Support', description='Helpdesk and admin tools')
        ]
        for r in rooms:
            if r.name == 'Reception':
                r.compromised = True
            db.session.add(r)
        db.session.commit()
    if Mission.query.count() == 0:
        missions = [
            Mission(name='Phishing Investigation', slug='phishing', difficulty='Beginner'),
            Mission(name='Fake Website Detector', slug='fakewebsite', difficulty='Beginner'),
            Mission(name='Password Strength', slug='password', difficulty='Intermediate'),
            Mission(name='USB Attack', slug='usb', difficulty='Intermediate'),
            Mission(name='Malware Detection', slug='malware', difficulty='Intermediate'),
            Mission(name='Ransomware Response', slug='ransomware', difficulty='Advanced'),
            Mission(name='Social Engineering Challenge', slug='social_engineering', difficulty='Advanced')
        ]
        db.session.add_all(missions)
        db.session.commit()
    # Seed default badges
    if Badge.query.count() == 0:
        b1 = Badge(name='Phishing Defender', description='Reported 1 phishing email', xp_threshold=100)
        b2 = Badge(name='SOC Expert', description='Investigated an incident in the Cyber Twin Office', xp_threshold=700)
        b3 = Badge(name='Cyber Hero', description='Earn 1000 XP', xp_threshold=1000)
        db.session.add_all([b1,b2,b3])
        db.session.commit()

@app.route('/')
def index():
    mission_count = Mission.query.count()
    user_count = User.query.count()
    return render_template('index.html', missions=mission_count, users=user_count)

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/contact', methods=['GET','POST'])
def contact():
    if request.method == 'POST':
        name = request.form.get('name', 'Guest')
        flash(f'Thanks, {name}! Your message has been received.', 'success')
        return redirect(url_for('contact'))
    return render_template('contact.html')

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        email = request.form['email']
        password = request.form['password']
        if User.query.filter_by(username=username).first() or User.query.filter_by(email=email).first():
            flash('User already exists', 'danger')
            return redirect(url_for('register'))
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful. Please login.', 'success')
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            session['user_id'] = user.id
            return redirect(url_for('dashboard'))
        flash('Invalid credentials', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    return redirect(url_for('login'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    scores = Score.query.filter_by(user_id=user.id).all()
    total_score = sum(s.score for s in scores)
    completed = len(scores)
    accuracy = int(total_score / (completed * 100) * 100) if completed else 0
    earned = []
    for b in Badge.query.order_by(Badge.xp_threshold):
        if user.xp >= b.xp_threshold:
            earned.append(b)
    return render_template(
        'dashboard.html',
        user=user,
        total_score=total_score,
        scores=scores,
        badges=earned,
        completed=completed,
        accuracy=accuracy
    )

@app.route('/missions')
def missions():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    missions = Mission.query.order_by(Mission.difficulty).all()
    return render_template('missions.html', user=user, missions=missions)

@app.route('/mission/<mission_name>', methods=['GET','POST'])
def mission(mission_name):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    mission = Mission.query.filter_by(slug=mission_name).first_or_404()
    if request.method == 'POST':
        choice = request.form.get('choice', '')
        score_value = 0
        if mission_name == 'password' and 'password' in request.form:
            pwd = request.form.get('password')
            crack = estimate_crack_time(pwd)
            flash(f'Estimated crack time: {crack}', 'info')
            if any(word in crack for word in ['years', 'days']) or len(pwd) >= 12:
                score_value = 100
        else:
            safe_choices = {
                'phishing': {'report'},
                'fakewebsite': {'suspicious'},
                'usb': {'scan', 'reject'},
                'malware': {'quarantine', 'delete'},
                'ransomware': {'disconnect', 'restore'},
                'social_engineering': {'verify', 'ignore'}
            }
            if choice in safe_choices.get(mission_name, set()):
                score_value = 100
        if score_value:
            user.xp += score_value
            user.level = 1 + (user.xp // 500)
            badge_awards = award_badges(user)
            db.session.add(user)
            db.session.add(Score(user_id=user.id, mission=mission_name, score=score_value))
            db.session.commit()
            try:
                summary = query_mentor(f"User {user.username} completed mission {mission_name} with choice={choice}")
            except Exception:
                summary = f"Completed {mission_name} with choice {choice}"
            db.session.add(Report(user_id=user.id, mission=mission_name, content=summary))
            db.session.commit()
            for badge in badge_awards:
                flash(f'Badge earned: {badge}', 'success')
            flash('Mission completed. Great work!', 'success')
        else:
            flash('That choice was risky. Review the guidance and try again.', 'warning')
        return redirect(url_for('dashboard'))
    return render_template(f'{mission_name}.html', user=user, mission=mission)

@app.route('/leaderboard')
def leaderboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    users = User.query.order_by(User.xp.desc()).all()
    leaderboard = []
    for idx, u in enumerate(users, start=1):
        completed = Score.query.filter_by(user_id=u.id).count()
        leaderboard.append({'rank': idx, 'username': u.username, 'xp': u.xp, 'completed': completed})
    return render_template('leaderboard.html', leaderboard=leaderboard)

@app.route('/certificate')
def certificate():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    return render_template('certificate.html', user=user)

@app.route('/soc')
def soc():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    alerts = sample_alerts()
    return render_template('soc.html', user=user, alerts=alerts)

@app.route('/mentor')
def mentor():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    openai_enabled = bool(os.environ.get('OPENAI_API_KEY'))
    return render_template('mentor.html', user=user, openai_enabled=openai_enabled)


@app.route('/learn')
def learn():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    return render_template('learn.html', user=user, resources=LEARNING_RESOURCES)


@app.route('/mentor/query', methods=['POST'])
def mentor_query():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    question = request.form.get('question', '')
    answer = query_mentor(question)
    user = User.query.get(session['user_id'])
    openai_enabled = bool(os.environ.get('OPENAI_API_KEY'))
    return render_template('mentor.html', user=user, answer=answer, openai_enabled=openai_enabled)

@app.route('/profile', methods=['GET','POST'])
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if request.method == 'POST':
        user.email = request.form.get('email', user.email)
        db.session.commit()
        flash('Profile updated.', 'success')
    return render_template('profile.html', user=user)

@app.route('/forgot-password', methods=['GET','POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Password reset link sent to your email (demo).', 'info')
        else:
            flash('Email not found.', 'warning')
    return render_template('forgot_password.html')

@app.route('/quiz', methods=['GET','POST'])
def quiz():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    level = request.args.get('level', 'Beginner')
    questions = QUIZ_QUESTIONS.get(level, QUIZ_QUESTIONS['Beginner'])
    quiz_result = None
    if request.method == 'POST':
        score = 0
        for idx, q in enumerate(questions):
            answer = request.form.get(f'answer_{idx}')
            if answer and answer.strip().lower() == q['answer'].strip().lower():
                score += 1
        total = len(questions)
        percent = int(score / total * 100) if total else 0
        user.xp += percent
        user.level = 1 + (user.xp // 500)
        badge_awards = award_badges(user)
        db.session.add(user)
        db.session.commit()
        for badge in badge_awards:
            flash(f'Badge earned: {badge}', 'success')
        quiz_result = {'score': score, 'total': total, 'percent': percent}
        flash(f'Quiz completed: {score}/{total} correct.', 'success')
    return render_template('quiz.html', user=user, level=level, questions=questions, result=quiz_result)


@app.route('/report')
def reports():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    reports = Report.query.filter_by(user_id=user.id).order_by(Report.created_at.desc()).all()
    return render_template('report.html', user=user, reports=reports)

@app.route('/cybertwin')
def cybertwin_index():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    rooms = OfficeRoom.query.all()
    if rooms and not any(room.compromised for room in rooms):
        incident = random.choice(rooms)
        incident.compromised = True
        db.session.add(incident)
        db.session.commit()
        flash('A new incident has been discovered in the Cyber Twin Office.', 'warning')
    active_incident = OfficeRoom.query.filter_by(compromised=True).first()
    return render_template('cybertwin/index.html', rooms=rooms, active_incident=active_incident)


@app.route('/cybertwin/room/<int:room_id>', methods=['GET','POST'])
def cybertwin_room(room_id):
    if 'user_id' not in session:
        return redirect(url_for('login'))
    room = OfficeRoom.query.get_or_404(room_id)
    if request.method == 'POST':
        action = request.form.get('action')
        user = User.query.get(session['user_id'])
        if action == 'investigate' and room.compromised:
            room.compromised = False
            db.session.add(room)
            user.xp += 150
            badge_awards = award_badges(user)
            db.session.add(Score(user_id=user.id, mission=f'cybertwin:{room.name}', score=150))
            db.session.commit()
            for badge in badge_awards:
                flash(f'Badge earned: {badge}', 'success')
            flash(f'You contained the incident in {room.name}.', 'success')
        elif action == 'isolate' and room.compromised:
            room.compromised = False
            db.session.add(room)
            user.xp += 100
            badge_awards = award_badges(user)
            db.session.add(Score(user_id=user.id, mission=f'cybertwin:{room.name}:isolate', score=100))
            db.session.commit()
            for badge in badge_awards:
                flash(f'Badge earned: {badge}', 'success')
            flash(f'You isolated the threat in {room.name}. Great containment.', 'success')
        elif action == 'ignore' and room.compromised:
            other = OfficeRoom.query.filter(OfficeRoom.id != room.id).order_by(db.func.random()).first()
            if other:
                other.compromised = True
                db.session.add(other)
                db.session.commit()
            flash('The attack spread! Time is critical.', 'danger')
        else:
            if not room.compromised:
                flash('This room is already secure. Return to the Office Map to find an active incident.', 'info')
            else:
                flash('Action did not change the outcome. Try investigate or isolate for active incidents.', 'info')
        return redirect(url_for('cybertwin_room', room_id=room.id))
    return render_template('cybertwin/room.html', room=room)


@app.route('/generate_certificate')
def generate_certificate():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    os.makedirs('certificates', exist_ok=True)
    filepath = os.path.join('certificates', f'certificate_{user.id}.pdf')
    if PDF_AVAILABLE:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font('Arial', 'B', 20)
        pdf.cell(0, 20, 'Certificate of Completion', new_x='LMARGIN', ln=1, align='C')
        pdf.ln(10)
        pdf.set_font('Arial', '', 14)
        pdf.cell(0, 10, f'Awarded to {user.username}', ln=1, align='C')
        pdf.cell(0, 10, f'For completing CyberVerse AI missions — Level {user.level}', ln=1, align='C')
        pdf.output(filepath)
    else:
        with open(filepath, 'w') as f:
            f.write(f'Certificate of Completion\nAwarded to {user.username}\nLevel {user.level}\n')
    return send_file(filepath, as_attachment=True, download_name=f'certificate_{user.username}.pdf', mimetype='application/pdf')


@app.route('/admin')
def admin_index():
    # simple admin access: only allow if username is 'admin'
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if user.username != 'admin':
        flash('Admin only area', 'danger')
        return redirect(url_for('dashboard'))
    rooms = OfficeRoom.query.all()
    badges = Badge.query.all()
    users = User.query.order_by(User.xp.desc()).all()
    return render_template('admin.html', rooms=rooms, badges=badges, users=users)


@app.route('/admin/missions/new', methods=['GET','POST'])
def admin_mission_new():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    user = User.query.get(session['user_id'])
    if user.username != 'admin':
        flash('Admin only area', 'danger')
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        name = request.form.get('name')
        slug = request.form.get('slug')
        difficulty = request.form.get('difficulty')
        m = Mission(name=name, slug=slug, difficulty=difficulty)
        db.session.add(m)
        db.session.commit()
        flash('Mission created', 'success')
        return redirect(url_for('admin_index'))
    return render_template('admin_mission_new.html')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
