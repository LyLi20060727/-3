"""
ПАНЕЛЬ АДМИНИСТРАТОРА РОК-КОНЦЕРТОВ
С регистрацией пользователей и разделением ролей
"""

from flask import Flask, render_template, request, redirect, url_for, flash, session
import sqlite3
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = 'rock-concert-secret-key-2024'
app.config['DATABASE'] = 'rock_concerts.db'

# ========== БАЗА ДАННЫХ ==========
def get_db():
    """Получение соединения с БД"""
    conn = sqlite3.connect(app.config['DATABASE'])
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Инициализация базы данных"""
    conn = get_db()
    c = conn.cursor()
    
    # Пользователи с ролями
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT,
            role TEXT DEFAULT 'user',  -- 'admin' или 'user'
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Концерты
    c.execute('''
        CREATE TABLE IF NOT EXISTS concerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            artist TEXT,
            date TEXT NOT NULL,
            venue TEXT,
            capacity INTEGER DEFAULT 1000,
            tickets_sold INTEGER DEFAULT 0,
            status TEXT DEFAULT 'planned',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Билеты
    c.execute('''
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            concert_id INTEGER,
            seat_number TEXT,
            price REAL DEFAULT 1000.0,
            purchase_date TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (concert_id) REFERENCES concerts(id)
        )
    ''')
    
    # Проверяем, есть ли админ
    c.execute("SELECT COUNT(*) FROM users WHERE username='admin'")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO users (username, password, role) VALUES ('admin', 'admin123', 'admin')")
        c.execute("INSERT INTO users (username, password, email) VALUES ('user1', 'user123', 'user1@example.com')")
    
    # Тестовые концерты
    c.execute("SELECT COUNT(*) FROM concerts")
    if c.fetchone()[0] == 0:
        test_concerts = [
            ('Рок-фестиваль 2024', 'Various Artists', '2024-12-15 19:00', 'Главная сцена', 5000, 3200, 'planned'),
            ('Metallica Live', 'Metallica', '2024-11-20 20:00', 'Стадион "Лужники"', 80000, 65000, 'active'),
            ('AC/DC Tour', 'AC/DC', '2024-10-10 20:00', 'Спорткомплекс', 15000, 12000, 'planned'),
        ]
        c.executemany('''
            INSERT INTO concerts (name, artist, date, venue, capacity, tickets_sold, status)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        ''', test_concerts)
    
    conn.commit()
    conn.close()

# ========== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ==========
def get_user_role(username):
    """Получить роль пользователя"""
    conn = get_db()
    user = conn.execute('SELECT role FROM users WHERE username = ?', (username,)).fetchone()
    conn.close()
    return user['role'] if user else None

def is_admin():
    """Проверить, является ли текущий пользователь админом"""
    if 'username' in session:
        return get_user_role(session['username']) == 'admin'
    return False

# ========== МАРШРУТЫ ==========
@app.route('/')
def home():
    """Главная страница"""
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    """Страница входа"""
    if 'username' in session:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        conn = get_db()
        user = conn.execute(
            'SELECT * FROM users WHERE username = ? AND password = ?',
            (username, password)
        ).fetchone()
        conn.close()
        
        if user:
            session['username'] = username
            session['user_id'] = user['id']
            session['role'] = user['role']
            flash(f'Добро пожаловать, {username}!', 'success')
            return redirect(url_for('dashboard'))
        else:
            return render_template('login.html', error='Неверный логин или пароль')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    """Регистрация нового пользователя"""
    if 'username' in session:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        email = request.form.get('email', '')
        
        conn = get_db()
        
        # Проверяем, есть ли уже такой пользователь
        existing = conn.execute(
            'SELECT id FROM users WHERE username = ?', (username,)
        ).fetchone()
        
        if existing:
            conn.close()
            return render_template('register.html', error='Пользователь с таким логином уже существует')
        
        # Создаём нового пользователя (роль 'user' по умолчанию)
        conn.execute(
            'INSERT INTO users (username, password, email) VALUES (?, ?, ?)',
            (username, password, email)
        )
        conn.commit()
        
        # Получаем ID нового пользователя
        user = conn.execute(
            'SELECT id, role FROM users WHERE username = ?', (username,)
        ).fetchone()
        conn.close()
        
        # Автоматически входим после регистрации
        session['username'] = username
        session['user_id'] = user['id']
        session['role'] = user['role']
        
        flash('Регистрация успешна! Добро пожаловать!', 'success')
        return redirect(url_for('dashboard'))
    
    return render_template('register.html')

@app.route('/dashboard')
def dashboard():
    """Панель управления (разная для админа и пользователя)"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    
    # Общая статистика
    total_concerts = conn.execute('SELECT COUNT(*) FROM concerts').fetchone()[0]
    active_concerts = conn.execute("SELECT COUNT(*) FROM concerts WHERE status='active'").fetchone()[0]
    total_tickets = conn.execute('SELECT SUM(tickets_sold) FROM concerts').fetchone()[0] or 0
    total_users = conn.execute('SELECT COUNT(*) FROM users').fetchone()[0]
    
    # Ближайшие концерты
    upcoming = conn.execute('''
        SELECT * FROM concerts 
        WHERE status IN ('planned', 'active')
        ORDER BY date ASC 
        LIMIT 5
    ''').fetchall()
    
    # Мои билеты (для пользователя)
    my_tickets_count = 0
    if 'user_id' in session:
        my_tickets_count = conn.execute(
            'SELECT COUNT(*) FROM tickets WHERE user_id = ?',
            (session['user_id'],)
        ).fetchone()[0]
    
    conn.close()
    
    # Определяем шаблон в зависимости от роли
    if is_admin():
        return render_template('admin_dashboard.html',
                             username=session['username'],
                             total_concerts=total_concerts,
                             active_concerts=active_concerts,
                             total_tickets=total_tickets,
                             total_users=total_users,
                             upcoming=upcoming)
    else:
        return render_template('user_dashboard.html',
                             username=session['username'],
                             total_concerts=total_concerts,
                             active_concerts=active_concerts,
                             my_tickets_count=my_tickets_count,
                             upcoming=upcoming)

@app.route('/concerts')
def concerts():
    """Список всех концертов"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    concerts_list = conn.execute('SELECT * FROM concerts ORDER BY date DESC').fetchall()
    conn.close()
    
    return render_template('concerts.html', 
                         concerts=concerts_list,
                         is_admin=is_admin(),
                         username=session['username'])

@app.route('/concerts/add', methods=['GET', 'POST'])
def add_concert():
    """Добавление нового концерта (только для админа)"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    if not is_admin():
        flash('Доступ запрещён. Только для администраторов.', 'error')
        return redirect(url_for('concerts'))
    
    if request.method == 'POST':
        name = request.form['name']
        artist = request.form['artist']
        date = request.form['date']
        venue = request.form['venue']
        capacity = request.form['capacity']
        
        conn = get_db()
        conn.execute('''
            INSERT INTO concerts (name, artist, date, venue, capacity)
            VALUES (?, ?, ?, ?, ?)
        ''', (name, artist, date, venue, capacity))
        conn.commit()
        conn.close()
        
        flash('Концерт добавлен успешно!', 'success')
        return redirect(url_for('concerts'))
    
    return render_template('concert_form.html', 
                         title='Добавить концерт',
                         is_admin=is_admin(),
                         username=session['username'])

@app.route('/concerts/<int:id>/edit', methods=['GET', 'POST'])
def edit_concert(id):
    """Редактирование концерта (только для админа)"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    if not is_admin():
        flash('Доступ запрещён. Только для администраторов.', 'error')
        return redirect(url_for('concerts'))
    
    conn = get_db()
    
    if request.method == 'POST':
        name = request.form['name']
        artist = request.form['artist']
        date = request.form['date']
        venue = request.form['venue']
        capacity = request.form['capacity']
        status = request.form['status']
        
        conn.execute('''
            UPDATE concerts 
            SET name=?, artist=?, date=?, venue=?, capacity=?, status=?
            WHERE id=?
        ''', (name, artist, date, venue, capacity, status, id))
        conn.commit()
        conn.close()
        
        flash('Концерт обновлён успешно!', 'success')
        return redirect(url_for('concerts'))
    
    # GET запрос - показываем форму
    concert = conn.execute('SELECT * FROM concerts WHERE id = ?', (id,)).fetchone()
    conn.close()
    
    if not concert:
        flash('Концерт не найден', 'error')
        return redirect(url_for('concerts'))
    
    return render_template('concert_form.html', 
                         concert=concert, 
                         title='Редактировать концерт',
                         is_admin=is_admin(),
                         username=session['username'])

@app.route('/concerts/<int:id>/delete', methods=['POST'])
def delete_concert(id):
    """Удаление концерта (только для админа)"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    if not is_admin():
        flash('Доступ запрещён. Только для администраторов.', 'error')
        return redirect(url_for('concerts'))
    
    conn = get_db()
    conn.execute("UPDATE concerts SET status='cancelled' WHERE id=?", (id,))
    conn.commit()
    conn.close()
    
    flash('Концерт отменён!', 'info')
    return redirect(url_for('concerts'))

@app.route('/buy_ticket/<int:concert_id>', methods=['POST'])
def buy_ticket(concert_id):
    """Покупка билета (для пользователей)"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    if is_admin():
        flash('Администраторы не могут покупать билеты', 'error')
        return redirect(url_for('concerts'))
    
    conn = get_db()
    
    # Проверяем, есть ли концерт
    concert = conn.execute('SELECT * FROM concerts WHERE id = ?', (concert_id,)).fetchone()
    if not concert:
        conn.close()
        flash('Концерт не найден', 'error')
        return redirect(url_for('concerts'))
    
    # Проверяем, есть ли свободные места
    if concert['tickets_sold'] >= concert['capacity']:
        conn.close()
        flash('Нет свободных мест на этот концерт', 'error')
        return redirect(url_for('concerts'))
    
    # Покупаем билет
    conn.execute('''
        INSERT INTO tickets (user_id, concert_id, seat_number)
        VALUES (?, ?, ?)
    ''', (session['user_id'], concert_id, f"A{concert['tickets_sold'] + 1}"))
    
    # Увеличиваем счётчик проданных билетов
    conn.execute('''
        UPDATE concerts 
        SET tickets_sold = tickets_sold + 1 
        WHERE id = ?
    ''', (concert_id,))
    
    conn.commit()
    conn.close()
    
    flash(f'Билет на "{concert["name"]}" куплен успешно!', 'success')
    return redirect(url_for('my_tickets'))

@app.route('/my_tickets')
def my_tickets():
    """Мои билеты (для пользователей)"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    if is_admin():
        return redirect(url_for('dashboard'))
    
    conn = get_db()
    tickets = conn.execute('''
        SELECT t.*, c.name as concert_name, c.date, c.venue 
        FROM tickets t
        JOIN concerts c ON t.concert_id = c.id
        WHERE t.user_id = ?
        ORDER BY t.purchase_date DESC
    ''', (session['user_id'],)).fetchall()
    
    conn.close()
    
    return render_template('my_tickets.html',
                         tickets=tickets,
                         username=session['username'])

@app.route('/profile')
def profile():
    """Профиль пользователя"""
    if 'username' not in session:
        return redirect(url_for('login'))
    
    conn = get_db()
    user = conn.execute(
        'SELECT username, email, role, created_at FROM users WHERE id = ?',
        (session['user_id'],)
    ).fetchone()
    conn.close()
    
    return render_template('profile.html',
                         user=user,
                         username=session['username'],
                         is_admin=is_admin())

@app.route('/logout')
def logout():
    """Выход из системы"""
    session.clear()
    flash('Вы вышли из системы', 'info')
    return redirect(url_for('home'))

# ========== ОШИБКИ ==========
@app.errorhandler(404)
def not_found(error):
    return render_template('404.html'), 404

@app.errorhandler(403)
def forbidden(error):
    return render_template('403.html'), 403

# ========== ЗАПУСК ==========
if __name__ == '__main__':
    # Инициализируем базу данных
    init_db()
    
    print("=" * 50)
    print("ПАНЕЛЬ АДМИНИСТРАТОРА РОК-КОНЦЕРТОВ")
    print("=" * 50)
    print("Доступен по адресу: http://127.0.0.1:5000")
    print("Тестовый админ: admin / admin123")
    print("Тестовый пользователь: user1 / user123")
    print("=" * 50)
    app.run(debug=True)
    # ========== ОБРАБОТКА ОШИБОК ==========

@app.errorhandler(404)
def page_not_found(error):
    """Обработка ошибки 404"""
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    """Обработка ошибки 500"""
    return render_template('500.html'), 500