import os
import sqlite3
import hashlib
import secrets
from datetime import datetime
from functools import wraps
from flask import (Flask, render_template, request, redirect, url_for,
                   session, flash, g)
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
app.config['UPLOAD_FOLDER'] = os.path.join('static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
DATABASE = 'pathstories.db'


# ─── DB HELPERS ──────────────────────────────────────────────────────────────

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(e=None):
    db = g.pop('db', None)
    if db:
        db.close()


def query_db(sql, args=(), one=False):
    cur = get_db().execute(sql, args)
    rv = cur.fetchall()
    return (rv[0] if rv else None) if one else rv


def execute_db(sql, args=()):
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def save_upload(file):
    if file and allowed_file(file.filename):
        filename = secrets.token_hex(16) + '_' + secure_filename(file.filename)
        path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        file.save(path)
        return filename
    return None


# ─── INIT DB ─────────────────────────────────────────────────────────────────

def init_db():
    db = sqlite3.connect(DATABASE)
    db.executescript('''
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    bio TEXT DEFAULT '',
    profile_pic TEXT DEFAULT '',
    join_date TEXT NOT NULL,
    is_admin INTEGER DEFAULT 0,
    is_active INTEGER DEFAULT 1,
    -- Reputation system (future)
    reputation_points INTEGER DEFAULT 0,
    rank TEXT DEFAULT 'Explorer'
);

CREATE TABLE IF NOT EXISTS places (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    name TEXT NOT NULL,
    state TEXT NOT NULL,
    country TEXT NOT NULL,
    description TEXT NOT NULL,
    best_season TEXT NOT NULL,
    estimated_budget INTEGER NOT NULL,
    cover_image TEXT DEFAULT '',
    categories TEXT NOT NULL,
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    place_id INTEGER REFERENCES places(id),
    title TEXT NOT NULL,
    story TEXT NOT NULL,
    days_spent INTEGER DEFAULT 1,
    total_budget INTEGER DEFAULT 0,
    transport_expenses INTEGER DEFAULT 0,
    food_expenses INTEGER DEFAULT 0,
    accommodation_expenses INTEGER DEFAULT 0,
    activity_expenses INTEGER DEFAULT 0,
    recommendations TEXT DEFAULT '',
    things_to_avoid TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS post_photos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL REFERENCES posts(id),
    filename TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS itinerary_days (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    post_id INTEGER NOT NULL REFERENCES posts(id),
    day_number INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS comments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    post_id INTEGER REFERENCES posts(id),
    parent_id INTEGER REFERENCES comments(id),
    body TEXT NOT NULL,
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    place_id INTEGER REFERENCES places(id),
    title TEXT NOT NULL,
    body TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS answers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id INTEGER NOT NULL REFERENCES questions(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL,
    upvotes INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS answer_votes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    answer_id INTEGER NOT NULL REFERENCES answers(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    UNIQUE(answer_id, user_id)
);

CREATE TABLE IF NOT EXISTS hidden_gems (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    place_id INTEGER REFERENCES places(id),
    name TEXT NOT NULL,
    description TEXT NOT NULL,
    gem_type TEXT NOT NULL,
    location_hint TEXT DEFAULT '',
    photo TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS warnings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    place_id INTEGER REFERENCES places(id),
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    warning_type TEXT NOT NULL,
    severity TEXT DEFAULT 'medium',
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS crowd_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    place_id INTEGER NOT NULL REFERENCES places(id),
    level TEXT NOT NULL,
    season TEXT NOT NULL,
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS recommendations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    budget INTEGER NOT NULL,
    duration INTEGER NOT NULL,
    season TEXT NOT NULL,
    interests TEXT NOT NULL,
    notes TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    is_active INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS recommendation_replies (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recommendation_id INTEGER NOT NULL REFERENCES recommendations(id),
    user_id INTEGER NOT NULL REFERENCES users(id),
    suggested_place TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bookmarks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    item_type TEXT NOT NULL,
    item_id INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE(user_id, item_type, item_id)
);

CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL REFERENCES users(id),
    item_type TEXT NOT NULL,
    item_id INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    is_resolved INTEGER DEFAULT 0
);
''')
    db.commit()

    # Seed admin
    now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    pw = hashlib.sha256('zentara0408'.encode()).hexdigest()
    db.execute('''
        INSERT OR IGNORE INTO users (username, email, password_hash, bio, join_date, is_admin)
        VALUES (?, ?, ?, ?, ?, 1)
    ''', ('ashish', 'admin@pathstories.com', pw, 'Platform administrator.', now))
    db.commit()
    db.close()


# ─── AUTH HELPERS ─────────────────────────────────────────────────────────────

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        user = query_db('SELECT * FROM users WHERE id=?', [session['user_id']], one=True)
        if not user or not user['is_admin']:
            flash('Access denied.', 'danger')
            return redirect(url_for('index'))
        return f(*args, **kwargs)
    return decorated


def hash_password(pw):
    return hashlib.sha256(pw.encode()).hexdigest()


def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def get_current_user():
    if 'user_id' in session:
        return query_db('SELECT * FROM users WHERE id=?', [session['user_id']], one=True)
    return None


@app.context_processor
def inject_user():
    return dict(current_user=get_current_user())


# ─── HOME ────────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    recent_posts = query_db('''
        SELECT p.*, u.username, u.profile_pic, pl.name AS place_name
        FROM posts p
        JOIN users u ON p.user_id = u.id
        LEFT JOIN places pl ON p.place_id = pl.id
        WHERE p.is_active=1
        ORDER BY p.created_at DESC LIMIT 6
    ''')
    popular_places = query_db('''
        SELECT pl.*, u.username,
               COUNT(p.id) AS post_count
        FROM places pl
        JOIN users u ON pl.user_id = u.id
        LEFT JOIN posts p ON p.place_id = pl.id AND p.is_active=1
        WHERE pl.is_active=1
        GROUP BY pl.id
        ORDER BY post_count DESC LIMIT 6
    ''')
    recent_gems = query_db('''
        SELECT g.*, u.username
        FROM hidden_gems g JOIN users u ON g.user_id=u.id
        WHERE g.is_active=1 ORDER BY g.created_at DESC LIMIT 3
    ''')
    stats = query_db('''
        SELECT
          (SELECT COUNT(*) FROM users WHERE is_active=1) AS users,
          (SELECT COUNT(*) FROM places WHERE is_active=1) AS places,
          (SELECT COUNT(*) FROM posts WHERE is_active=1) AS posts,
          (SELECT COUNT(*) FROM questions WHERE is_active=1) AS questions
    ''', one=True)
    return render_template('index.html', recent_posts=recent_posts,
                           popular_places=popular_places, recent_gems=recent_gems,
                           stats=stats)


# ─── AUTH ────────────────────────────────────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username'].strip()
        email = request.form['email'].strip().lower()
        password = request.form['password']
        if not username or not email or not password:
            flash('All fields are required.', 'danger')
            return redirect(url_for('register'))
        if len(password) < 6:
            flash('Password must be at least 6 characters.', 'danger')
            return redirect(url_for('register'))
        existing = query_db('SELECT id FROM users WHERE username=? OR email=?',
                            [username, email], one=True)
        if existing:
            flash('Username or email already taken.', 'danger')
            return redirect(url_for('register'))
        uid = execute_db(
            'INSERT INTO users (username, email, password_hash, join_date) VALUES (?,?,?,?)',
            [username, email, hash_password(password), now()])
        session['user_id'] = uid
        session['username'] = username
        flash(f'Welcome to PathStories, {username}!', 'success')
        return redirect(url_for('index'))
    return render_template('auth/register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identifier = request.form['identifier'].strip()
        password = request.form['password']
        user = query_db(
            'SELECT * FROM users WHERE (username=? OR email=?) AND is_active=1',
            [identifier, identifier], one=True)
        if not user or user['password_hash'] != hash_password(password):
            flash('Invalid credentials.', 'danger')
            return redirect(url_for('login'))
        session['user_id'] = user['id']
        session['username'] = user['username']
        session['is_admin'] = bool(user['is_admin'])
        flash(f'Welcome back, {user["username"]}!', 'success')
        return redirect(url_for('index'))
    return render_template('auth/login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))


# ─── PROFILE ─────────────────────────────────────────────────────────────────

@app.route('/profile/<username>')
def profile(username):
    user = query_db('SELECT * FROM users WHERE username=? AND is_active=1',
                    [username], one=True)
    if not user:
        flash('User not found.', 'danger')
        return redirect(url_for('index'))
    posts = query_db('''
        SELECT p.*, pl.name AS place_name FROM posts p
        LEFT JOIN places pl ON p.place_id=pl.id
        WHERE p.user_id=? AND p.is_active=1 ORDER BY p.created_at DESC
    ''', [user['id']])
    places = query_db('SELECT * FROM places WHERE user_id=? AND is_active=1 ORDER BY created_at DESC',
                      [user['id']])
    questions = query_db('SELECT * FROM questions WHERE user_id=? AND is_active=1 ORDER BY created_at DESC',
                         [user['id']])
    return render_template('profile/index.html', profile_user=user,
                           posts=posts, places=places, questions=questions)


@app.route('/profile/edit', methods=['GET', 'POST'])
@login_required
def edit_profile():
    user = get_current_user()
    if request.method == 'POST':
        bio = request.form.get('bio', '').strip()
        pic_file = request.files.get('profile_pic')
        pic = save_upload(pic_file) or user['profile_pic']
        execute_db('UPDATE users SET bio=?, profile_pic=? WHERE id=?',
                   [bio, pic, user['id']])
        flash('Profile updated!', 'success')
        return redirect(url_for('profile', username=user['username']))
    return render_template('profile/edit.html', user=user)


# ─── PLACES ──────────────────────────────────────────────────────────────────

@app.route('/places')
def places():
    category = request.args.get('category', '')
    season = request.args.get('season', '')
    country = request.args.get('country', '')
    q = request.args.get('q', '')
    sql = '''SELECT pl.*, u.username,
                    COUNT(p.id) AS post_count,
                    AVG(p.total_budget) AS avg_budget,
                    MIN(p.total_budget) AS min_budget,
                    MAX(p.total_budget) AS max_budget
             FROM places pl JOIN users u ON pl.user_id=u.id
             LEFT JOIN posts p ON p.place_id=pl.id AND p.is_active=1
             WHERE pl.is_active=1'''
    args = []
    if category:
        sql += ' AND pl.categories LIKE ?'
        args.append(f'%{category}%')
    if season:
        sql += ' AND pl.best_season LIKE ?'
        args.append(f'%{season}%')
    if country:
        sql += ' AND pl.country LIKE ?'
        args.append(f'%{country}%')
    if q:
        sql += ' AND (pl.name LIKE ? OR pl.state LIKE ? OR pl.description LIKE ?)'
        args += [f'%{q}%', f'%{q}%', f'%{q}%']
    sql += ' GROUP BY pl.id ORDER BY post_count DESC'
    all_places = query_db(sql, args)
    return render_template('places/index.html', places=all_places,
                           category=category, season=season, country=country, q=q)


@app.route('/places/<int:place_id>')
def place_detail(place_id):
    place = query_db('''
        SELECT pl.*, u.username, u.profile_pic FROM places pl
        JOIN users u ON pl.user_id=u.id WHERE pl.id=? AND pl.is_active=1
    ''', [place_id], one=True)
    if not place:
        flash('Place not found.', 'danger')
        return redirect(url_for('places'))
    posts = query_db('''
        SELECT p.*, u.username FROM posts p JOIN users u ON p.user_id=u.id
        WHERE p.place_id=? AND p.is_active=1 ORDER BY p.created_at DESC
    ''', [place_id])
    budget_stats = query_db('''
        SELECT MIN(total_budget) AS min_b, MAX(total_budget) AS max_b,
               AVG(total_budget) AS avg_b, COUNT(*) AS cnt
        FROM posts WHERE place_id=? AND is_active=1 AND total_budget > 0
    ''', [place_id], one=True)
    questions = query_db('''
        SELECT q.*, u.username FROM questions q JOIN users u ON q.user_id=u.id
        WHERE q.place_id=? AND q.is_active=1 ORDER BY q.created_at DESC LIMIT 5
    ''', [place_id])
    gems = query_db('''
        SELECT g.*, u.username FROM hidden_gems g JOIN users u ON g.user_id=u.id
        WHERE g.place_id=? AND g.is_active=1 ORDER BY g.created_at DESC LIMIT 4
    ''', [place_id])
    warnings = query_db('''
        SELECT w.*, u.username FROM warnings w JOIN users u ON w.user_id=u.id
        WHERE w.place_id=? AND w.is_active=1 ORDER BY w.created_at DESC LIMIT 4
    ''', [place_id])
    crowd = query_db('''
        SELECT level, COUNT(*) AS cnt FROM crowd_reports
        WHERE place_id=? GROUP BY level
    ''', [place_id])
    is_bookmarked = False
    if 'user_id' in session:
        bk = query_db('SELECT id FROM bookmarks WHERE user_id=? AND item_type=? AND item_id=?',
                      [session['user_id'], 'place', place_id], one=True)
        is_bookmarked = bk is not None
    return render_template('places/detail.html', place=place, posts=posts,
                           budget_stats=budget_stats, questions=questions,
                           gems=gems, warnings=warnings, crowd=crowd,
                           is_bookmarked=is_bookmarked)


@app.route('/places/add', methods=['GET', 'POST'])
@login_required
def add_place():
    if request.method == 'POST':
        name = request.form['name'].strip()
        state = request.form['state'].strip()
        country = request.form['country'].strip()
        description = request.form['description'].strip()
        best_season = request.form['best_season'].strip()
        estimated_budget = int(request.form.get('estimated_budget', 0))
        categories = ','.join(request.form.getlist('categories'))
        img = save_upload(request.files.get('cover_image')) or ''
        pid = execute_db('''
            INSERT INTO places (user_id, name, state, country, description,
                best_season, estimated_budget, cover_image, categories, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        ''', [session['user_id'], name, state, country, description,
              best_season, estimated_budget, img, categories, now()])
        flash('Place added!', 'success')
        return redirect(url_for('place_detail', place_id=pid))
    return render_template('places/add.html')


# ─── POSTS ───────────────────────────────────────────────────────────────────

@app.route('/posts')
def posts():
    q = request.args.get('q', '')
    place_id = request.args.get('place_id', '')
    sql = '''SELECT p.*, u.username, u.profile_pic, pl.name AS place_name
             FROM posts p JOIN users u ON p.user_id=u.id
             LEFT JOIN places pl ON p.place_id=pl.id
             WHERE p.is_active=1'''
    args = []
    if q:
        sql += ' AND (p.title LIKE ? OR p.story LIKE ?)'
        args += [f'%{q}%', f'%{q}%']
    if place_id:
        sql += ' AND p.place_id=?'
        args.append(place_id)
    sql += ' ORDER BY p.created_at DESC'
    all_posts = query_db(sql, args)
    return render_template('posts/index.html', posts=all_posts, q=q)


@app.route('/posts/<int:post_id>')
def post_detail(post_id):
    post = query_db('''
        SELECT p.*, u.username, u.profile_pic, pl.name AS place_name
        FROM posts p JOIN users u ON p.user_id=u.id
        LEFT JOIN places pl ON p.place_id=pl.id
        WHERE p.id=? AND p.is_active=1
    ''', [post_id], one=True)
    if not post:
        flash('Post not found.', 'danger')
        return redirect(url_for('posts'))
    photos = query_db('SELECT * FROM post_photos WHERE post_id=?', [post_id])
    itinerary = query_db('SELECT * FROM itinerary_days WHERE post_id=? ORDER BY day_number', [post_id])
    comments = query_db('''
        SELECT c.*, u.username, u.profile_pic FROM comments c
        JOIN users u ON c.user_id=u.id
        WHERE c.post_id=? AND c.parent_id IS NULL AND c.is_active=1
        ORDER BY c.created_at ASC
    ''', [post_id])
    comment_replies = {}
    for c in comments:
        replies = query_db('''
            SELECT c.*, u.username, u.profile_pic FROM comments c
            JOIN users u ON c.user_id=u.id
            WHERE c.parent_id=? AND c.is_active=1 ORDER BY c.created_at ASC
        ''', [c['id']])
        comment_replies[c['id']] = replies
    is_bookmarked = False
    if 'user_id' in session:
        bk = query_db('SELECT id FROM bookmarks WHERE user_id=? AND item_type=? AND item_id=?',
                      [session['user_id'], 'post', post_id], one=True)
        is_bookmarked = bk is not None
    return render_template('posts/detail.html', post=post, photos=photos,
                           itinerary=itinerary, comments=comments,
                           comment_replies=comment_replies, is_bookmarked=is_bookmarked)


@app.route('/posts/add', methods=['GET', 'POST'])
@login_required
def add_post():
    places_list = query_db('SELECT id, name, country FROM places WHERE is_active=1 ORDER BY name')
    if request.method == 'POST':
        title = request.form['title'].strip()
        story = request.form['story'].strip()
        place_id = request.form.get('place_id') or None
        days_spent = int(request.form.get('days_spent', 1))
        total_budget = int(request.form.get('total_budget', 0))
        transport = int(request.form.get('transport_expenses', 0))
        food = int(request.form.get('food_expenses', 0))
        accommodation = int(request.form.get('accommodation_expenses', 0))
        activity = int(request.form.get('activity_expenses', 0))
        recommendations = request.form.get('recommendations', '').strip()
        things_to_avoid = request.form.get('things_to_avoid', '').strip()

        pid = execute_db('''
            INSERT INTO posts (user_id, place_id, title, story, days_spent,
                total_budget, transport_expenses, food_expenses,
                accommodation_expenses, activity_expenses,
                recommendations, things_to_avoid, created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)
        ''', [session['user_id'], place_id, title, story, days_spent,
              total_budget, transport, food, accommodation, activity,
              recommendations, things_to_avoid, now()])

        # Save photos
        for f in request.files.getlist('photos'):
            fname = save_upload(f)
            if fname:
                execute_db('INSERT INTO post_photos (post_id, filename) VALUES (?,?)', [pid, fname])

        # Save itinerary
        day_titles = request.form.getlist('day_title[]')
        day_descs = request.form.getlist('day_desc[]')
        for i, (dt, dd) in enumerate(zip(day_titles, day_descs), 1):
            if dt.strip():
                execute_db('''
                    INSERT INTO itinerary_days (post_id, day_number, title, description)
                    VALUES (?,?,?,?)
                ''', [pid, i, dt.strip(), dd.strip()])

        flash('Travel experience posted!', 'success')
        return redirect(url_for('post_detail', post_id=pid))
    return render_template('posts/add.html', places=places_list)


# ─── COMMENTS ────────────────────────────────────────────────────────────────

@app.route('/posts/<int:post_id>/comment', methods=['POST'])
@login_required
def add_comment(post_id):
    body = request.form.get('body', '').strip()
    parent_id = request.form.get('parent_id') or None
    if body:
        execute_db('''
            INSERT INTO comments (user_id, post_id, parent_id, body, created_at)
            VALUES (?,?,?,?,?)
        ''', [session['user_id'], post_id, parent_id, body, now()])
        flash('Comment added!', 'success')
    return redirect(url_for('post_detail', post_id=post_id))


# ─── Q & A ───────────────────────────────────────────────────────────────────

@app.route('/qa')
def qa():
    q = request.args.get('q', '')
    place_id = request.args.get('place_id', '')
    sql = '''SELECT q.*, u.username,
                    (SELECT COUNT(*) FROM answers WHERE question_id=q.id AND is_active=1) AS answer_count,
                    pl.name AS place_name
             FROM questions q JOIN users u ON q.user_id=u.id
             LEFT JOIN places pl ON q.place_id=pl.id
             WHERE q.is_active=1'''
    args = []
    if q:
        sql += ' AND (q.title LIKE ? OR q.body LIKE ?)'
        args += [f'%{q}%', f'%{q}%']
    if place_id:
        sql += ' AND q.place_id=?'
        args.append(place_id)
    sql += ' ORDER BY q.created_at DESC'
    questions = query_db(sql, args)
    return render_template('qa/index.html', questions=questions, q=q)


@app.route('/qa/<int:question_id>')
def qa_detail(question_id):
    question = query_db('''
        SELECT q.*, u.username, u.profile_pic, pl.name AS place_name
        FROM questions q JOIN users u ON q.user_id=u.id
        LEFT JOIN places pl ON q.place_id=pl.id
        WHERE q.id=? AND q.is_active=1
    ''', [question_id], one=True)
    if not question:
        flash('Question not found.', 'danger')
        return redirect(url_for('qa'))
    answers = query_db('''
        SELECT a.*, u.username, u.profile_pic FROM answers a
        JOIN users u ON a.user_id=u.id
        WHERE a.question_id=? AND a.is_active=1
        ORDER BY a.upvotes DESC, a.created_at ASC
    ''', [question_id])
    user_votes = set()
    if 'user_id' in session:
        votes = query_db('SELECT answer_id FROM answer_votes WHERE user_id=?',
                         [session['user_id']])
        user_votes = {v['answer_id'] for v in votes}
    return render_template('qa/detail.html', question=question,
                           answers=answers, user_votes=user_votes)


@app.route('/qa/ask', methods=['GET', 'POST'])
@login_required
def ask_question():
    places_list = query_db('SELECT id, name FROM places WHERE is_active=1 ORDER BY name')
    if request.method == 'POST':
        title = request.form['title'].strip()
        body = request.form.get('body', '').strip()
        place_id = request.form.get('place_id') or None
        qid = execute_db('''
            INSERT INTO questions (user_id, place_id, title, body, created_at)
            VALUES (?,?,?,?,?)
        ''', [session['user_id'], place_id, title, body, now()])
        flash('Question posted!', 'success')
        return redirect(url_for('qa_detail', question_id=qid))
    return render_template('qa/ask.html', places=places_list)


@app.route('/qa/<int:question_id>/answer', methods=['POST'])
@login_required
def add_answer(question_id):
    body = request.form.get('body', '').strip()
    if body:
        execute_db('''
            INSERT INTO answers (question_id, user_id, body, created_at)
            VALUES (?,?,?,?)
        ''', [question_id, session['user_id'], body, now()])
        flash('Answer posted!', 'success')
    return redirect(url_for('qa_detail', question_id=question_id))


@app.route('/answers/<int:answer_id>/upvote', methods=['POST'])
@login_required
def upvote_answer(answer_id):
    try:
        execute_db('INSERT INTO answer_votes (answer_id, user_id) VALUES (?,?)',
                   [answer_id, session['user_id']])
        execute_db('UPDATE answers SET upvotes = upvotes + 1 WHERE id=?', [answer_id])
    except Exception:
        pass
    answer = query_db('SELECT question_id FROM answers WHERE id=?', [answer_id], one=True)
    if answer:
        return redirect(url_for('qa_detail', question_id=answer['question_id']))
    return redirect(url_for('qa'))


# ─── HIDDEN GEMS ─────────────────────────────────────────────────────────────

@app.route('/hidden-gems')
def hidden_gems():
    gem_type = request.args.get('type', '')
    sql = '''SELECT g.*, u.username, pl.name AS place_name
             FROM hidden_gems g JOIN users u ON g.user_id=u.id
             LEFT JOIN places pl ON g.place_id=pl.id
             WHERE g.is_active=1'''
    args = []
    if gem_type:
        sql += ' AND g.gem_type=?'
        args.append(gem_type)
    sql += ' ORDER BY g.created_at DESC'
    gems = query_db(sql, args)
    return render_template('hidden_gems/index.html', gems=gems, gem_type=gem_type)


@app.route('/hidden-gems/add', methods=['GET', 'POST'])
@login_required
def add_gem():
    places_list = query_db('SELECT id, name FROM places WHERE is_active=1 ORDER BY name')
    if request.method == 'POST':
        name = request.form['name'].strip()
        description = request.form['description'].strip()
        gem_type = request.form['gem_type'].strip()
        location_hint = request.form.get('location_hint', '').strip()
        place_id = request.form.get('place_id') or None
        photo = save_upload(request.files.get('photo')) or ''
        execute_db('''
            INSERT INTO hidden_gems (user_id, place_id, name, description,
                gem_type, location_hint, photo, created_at)
            VALUES (?,?,?,?,?,?,?,?)
        ''', [session['user_id'], place_id, name, description, gem_type,
              location_hint, photo, now()])
        flash('Hidden gem added!', 'success')
        return redirect(url_for('hidden_gems'))
    return render_template('hidden_gems/add.html', places=places_list)


# ─── WARNINGS ────────────────────────────────────────────────────────────────

@app.route('/warnings')
def warnings():
    w_type = request.args.get('type', '')
    sql = '''SELECT w.*, u.username, pl.name AS place_name
             FROM warnings w JOIN users u ON w.user_id=u.id
             LEFT JOIN places pl ON w.place_id=pl.id
             WHERE w.is_active=1'''
    args = []
    if w_type:
        sql += ' AND w.warning_type=?'
        args.append(w_type)
    sql += ' ORDER BY w.created_at DESC'
    warns = query_db(sql, args)
    return render_template('warnings/index.html', warnings=warns, w_type=w_type)


@app.route('/warnings/add', methods=['GET', 'POST'])
@login_required
def add_warning():
    places_list = query_db('SELECT id, name FROM places WHERE is_active=1 ORDER BY name')
    if request.method == 'POST':
        title = request.form['title'].strip()
        description = request.form['description'].strip()
        w_type = request.form['warning_type'].strip()
        severity = request.form.get('severity', 'medium')
        place_id = request.form.get('place_id') or None
        execute_db('''
            INSERT INTO warnings (user_id, place_id, title, description,
                warning_type, severity, created_at)
            VALUES (?,?,?,?,?,?,?)
        ''', [session['user_id'], place_id, title, description, w_type, severity, now()])
        flash('Warning added!', 'success')
        return redirect(url_for('warnings'))
    return render_template('warnings/add.html', places=places_list)


# ─── RECOMMENDATIONS ─────────────────────────────────────────────────────────

@app.route('/recommendations')
def recommendations():
    recs = query_db('''
        SELECT r.*, u.username,
               (SELECT COUNT(*) FROM recommendation_replies WHERE recommendation_id=r.id) AS reply_count
        FROM recommendations r JOIN users u ON r.user_id=u.id
        WHERE r.is_active=1 ORDER BY r.created_at DESC
    ''')
    return render_template('recommendations/index.html', recs=recs)


@app.route('/recommendations/<int:rec_id>')
def recommendation_detail(rec_id):
    rec = query_db('''
        SELECT r.*, u.username FROM recommendations r
        JOIN users u ON r.user_id=u.id WHERE r.id=? AND r.is_active=1
    ''', [rec_id], one=True)
    if not rec:
        flash('Not found.', 'danger')
        return redirect(url_for('recommendations'))
    replies = query_db('''
        SELECT rr.*, u.username FROM recommendation_replies rr
        JOIN users u ON rr.user_id=u.id WHERE rr.recommendation_id=?
        ORDER BY rr.created_at ASC
    ''', [rec_id])
    return render_template('recommendations/detail.html', rec=rec, replies=replies)


@app.route('/recommendations/new', methods=['GET', 'POST'])
@login_required
def new_recommendation():
    if request.method == 'POST':
        budget = int(request.form.get('budget', 0))
        duration = int(request.form.get('duration', 1))
        season = request.form['season'].strip()
        interests = ','.join(request.form.getlist('interests'))
        notes = request.form.get('notes', '').strip()
        rid = execute_db('''
            INSERT INTO recommendations (user_id, budget, duration, season, interests, notes, created_at)
            VALUES (?,?,?,?,?,?,?)
        ''', [session['user_id'], budget, duration, season, interests, notes, now()])
        flash('Recommendation request posted!', 'success')
        return redirect(url_for('recommendation_detail', rec_id=rid))
    return render_template('recommendations/new.html')


@app.route('/recommendations/<int:rec_id>/reply', methods=['POST'])
@login_required
def reply_recommendation(rec_id):
    suggested = request.form.get('suggested_place', '').strip()
    reason = request.form.get('reason', '').strip()
    if suggested and reason:
        execute_db('''
            INSERT INTO recommendation_replies (recommendation_id, user_id, suggested_place, reason, created_at)
            VALUES (?,?,?,?,?)
        ''', [rec_id, session['user_id'], suggested, reason, now()])
        flash('Reply posted!', 'success')
    return redirect(url_for('recommendation_detail', rec_id=rec_id))


# ─── SEARCH ──────────────────────────────────────────────────────────────────

@app.route('/search')
def search():
    q = request.args.get('q', '').strip()
    filter_type = request.args.get('type', 'all')
    results = {'places': [], 'posts': [], 'users': [], 'questions': []}
    if q:
        if filter_type in ('all', 'places'):
            results['places'] = query_db('''
                SELECT pl.*, u.username FROM places pl JOIN users u ON pl.user_id=u.id
                WHERE pl.is_active=1 AND (pl.name LIKE ? OR pl.state LIKE ? OR pl.description LIKE ?)
                ORDER BY pl.name LIMIT 10
            ''', [f'%{q}%', f'%{q}%', f'%{q}%'])
        if filter_type in ('all', 'posts'):
            results['posts'] = query_db('''
                SELECT p.*, u.username, pl.name AS place_name
                FROM posts p JOIN users u ON p.user_id=u.id
                LEFT JOIN places pl ON p.place_id=pl.id
                WHERE p.is_active=1 AND (p.title LIKE ? OR p.story LIKE ?)
                ORDER BY p.created_at DESC LIMIT 10
            ''', [f'%{q}%', f'%{q}%'])
        if filter_type in ('all', 'users'):
            results['users'] = query_db('''
                SELECT * FROM users WHERE is_active=1 AND username LIKE ?
                ORDER BY username LIMIT 10
            ''', [f'%{q}%'])
        if filter_type in ('all', 'questions'):
            results['questions'] = query_db('''
                SELECT q.*, u.username FROM questions q JOIN users u ON q.user_id=u.id
                WHERE q.is_active=1 AND (q.title LIKE ? OR q.body LIKE ?)
                ORDER BY q.created_at DESC LIMIT 10
            ''', [f'%{q}%', f'%{q}%'])
    return render_template('search/results.html', results=results, q=q, filter_type=filter_type)


# ─── BOOKMARKS ───────────────────────────────────────────────────────────────

@app.route('/bookmark/<item_type>/<int:item_id>', methods=['POST'])
@login_required
def toggle_bookmark(item_type, item_id):
    existing = query_db('SELECT id FROM bookmarks WHERE user_id=? AND item_type=? AND item_id=?',
                        [session['user_id'], item_type, item_id], one=True)
    if existing:
        execute_db('DELETE FROM bookmarks WHERE id=?', [existing['id']])
        flash('Bookmark removed.', 'info')
    else:
        execute_db('INSERT INTO bookmarks (user_id, item_type, item_id, created_at) VALUES (?,?,?,?)',
                   [session['user_id'], item_type, item_id, now()])
        flash('Bookmarked!', 'success')
    ref = request.referrer or url_for('index')
    return redirect(ref)


@app.route('/bookmarks')
@login_required
def bookmarks():
    bks = query_db('SELECT * FROM bookmarks WHERE user_id=? ORDER BY created_at DESC',
                   [session['user_id']])
    items = []
    for bk in bks:
        item = None
        if bk['item_type'] == 'place':
            item = query_db('SELECT id, name AS title, cover_image AS img FROM places WHERE id=?',
                            [bk['item_id']], one=True)
        elif bk['item_type'] == 'post':
            item = query_db('SELECT id, title, "" AS img FROM posts WHERE id=?',
                            [bk['item_id']], one=True)
        if item:
            items.append({'type': bk['item_type'], 'item': item, 'bk_id': bk['id']})
    return render_template('profile/bookmarks.html', items=items)


# ─── CROWD REPORT ────────────────────────────────────────────────────────────

@app.route('/crowd-report/<int:place_id>', methods=['POST'])
@login_required
def crowd_report(place_id):
    level = request.form.get('level')
    season = request.form.get('season', '').strip()
    notes = request.form.get('notes', '').strip()
    if level in ('low', 'medium', 'high') and season:
        execute_db('''
            INSERT INTO crowd_reports (user_id, place_id, level, season, notes, created_at)
            VALUES (?,?,?,?,?,?)
        ''', [session['user_id'], place_id, level, season, notes, now()])
        flash('Crowd report submitted!', 'success')
    return redirect(url_for('place_detail', place_id=place_id))


# ─── REPORT ──────────────────────────────────────────────────────────────────

@app.route('/report', methods=['POST'])
@login_required
def report_item():
    item_type = request.form.get('item_type')
    item_id = int(request.form.get('item_id', 0))
    reason = request.form.get('reason', '').strip()
    if item_type and item_id and reason:
        execute_db('''
            INSERT INTO reports (reporter_id, item_type, item_id, reason, created_at)
            VALUES (?,?,?,?,?)
        ''', [session['user_id'], item_type, item_id, reason, now()])
        flash('Report submitted. Thank you!', 'success')
    ref = request.referrer or url_for('index')
    return redirect(ref)


# ─── ADMIN ───────────────────────────────────────────────────────────────────

@app.route('/admin')
@admin_required
def admin_dashboard():
    stats = query_db('''
        SELECT
          (SELECT COUNT(*) FROM users) AS users,
          (SELECT COUNT(*) FROM places) AS places,
          (SELECT COUNT(*) FROM posts) AS posts,
          (SELECT COUNT(*) FROM questions) AS questions,
          (SELECT COUNT(*) FROM reports WHERE is_resolved=0) AS pending_reports
    ''', one=True)
    recent_users = query_db('SELECT * FROM users ORDER BY join_date DESC LIMIT 10')
    recent_reports = query_db('''
        SELECT r.*, u.username AS reporter FROM reports r
        JOIN users u ON r.reporter_id=u.id
        WHERE r.is_resolved=0 ORDER BY r.created_at DESC LIMIT 20
    ''')
    return render_template('admin/dashboard.html', stats=stats,
                           recent_users=recent_users, recent_reports=recent_reports)


@app.route('/admin/users')
@admin_required
def admin_users():
    users = query_db('SELECT * FROM users ORDER BY join_date DESC')
    return render_template('admin/users.html', users=users)


@app.route('/admin/toggle-user/<int:user_id>', methods=['POST'])
@admin_required
def toggle_user(user_id):
    user = query_db('SELECT * FROM users WHERE id=?', [user_id], one=True)
    if user:
        new_status = 0 if user['is_active'] else 1
        execute_db('UPDATE users SET is_active=? WHERE id=?', [new_status, user_id])
        action = 'activated' if new_status else 'deactivated'
        flash(f'User {action}.', 'success')
    return redirect(url_for('admin_users'))


@app.route('/admin/delete-post/<int:post_id>', methods=['POST'])
@admin_required
def admin_delete_post(post_id):
    execute_db('UPDATE posts SET is_active=0 WHERE id=?', [post_id])
    flash('Post removed.', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/delete-place/<int:place_id>', methods=['POST'])
@admin_required
def admin_delete_place(place_id):
    execute_db('UPDATE places SET is_active=0 WHERE id=?', [place_id])
    flash('Place removed.', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/resolve-report/<int:report_id>', methods=['POST'])
@admin_required
def resolve_report(report_id):
    execute_db('UPDATE reports SET is_resolved=1 WHERE id=?', [report_id])
    flash('Report resolved.', 'success')
    return redirect(url_for('admin_dashboard'))


@app.route('/admin/posts')
@admin_required
def admin_posts():
    all_posts = query_db('''
        SELECT p.*, u.username FROM posts p JOIN users u ON p.user_id=u.id
        ORDER BY p.created_at DESC
    ''')
    return render_template('admin/posts.html', posts=all_posts)


if __name__ == '__main__':
    os.makedirs('static/uploads', exist_ok=True)
    init_db()
    app.run(debug=True)
