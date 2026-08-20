# app.py — KrishiAdvisor V2
# Multi-page Flask application for Indian farmers

import os, json, hashlib, datetime, sys
os.environ.setdefault('PYTHONIOENCODING', 'utf-8')
if sys.stdout.encoding and sys.stdout.encoding.lower() != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
from functools import wraps
from flask import (Flask, render_template, request, jsonify,
                   redirect, url_for, session, flash, g)
from database import get_db, init_db, seed_price_history
from ai_engine import full_analysis, predict_prices
from jwt_helper import generate_jwt, decode_jwt, extract_jwt_from_request

from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'krishi-v2-secret-2024-maharashtra')
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'uploads')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['PERMANENT_SESSION_LIFETIME'] = datetime.timedelta(days=7)
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Auto-initialize database schema and seeds on app load (required for WSGI servers)
try:
    init_db()
    seed_price_history()
except Exception as _e:
    pass



# ══════════════════════════════════════════════════════════════════════════════
#  SECURITY HEADERS & HELPERS
# ══════════════════════════════════════════════════════════════════════════════

@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    return response

def hash_pw(pw): 
    """Generate a secure PBKDF2/scrypt password hash."""
    return generate_password_hash(pw)

def verify_password(stored_hash, password):
    """
    Verify password against stored hash with backward compatibility for legacy sha256 hashes.
    """
    if not stored_hash or not password:
        return False
    if str(stored_hash).startswith(('pbkdf2:', 'scrypt:', 'argon2:')):
        return check_password_hash(stored_hash, password)
    # Legacy SHA-256 comparison fallback
    import hmac
    legacy_hash = hashlib.sha256(password.encode()).hexdigest()
    return hmac.compare_digest(str(stored_hash), legacy_hash)


def get_current_user():
    """
    Retrieve currently authenticated user from either:
    1. Flask session ('user_id')
    2. JWT Token (Authorization: Bearer <token>, X-Access-Token header, query, or body)
    """
    user_id = None

    # 1. Check Flask session
    if 'user_id' in session:
        user_id = session['user_id']

    # 2. Check JWT Token
    if not user_id:
        token = extract_jwt_from_request(request)
        if token:
            try:
                payload = decode_jwt(token, app.secret_key)
                user_id = payload.get('user_id')
            except Exception:
                pass

    if not user_id:
        return None

    conn = get_db()
    user = conn.execute('SELECT * FROM users WHERE id=?', (user_id,)).fetchone()
    conn.close()
    return user

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        user = get_current_user()
        if not user:
            # Check if this is an API call or JSON request
            if request.path.startswith('/api/') or request.is_json or request.headers.get('Accept') == 'application/json':
                return jsonify({
                    'error': 'JWT token missing, expired, or invalid. Please provide valid Authorization: Bearer <token>.',
                    'code': 'JWT_UNAUTHORIZED'
                }), 401
            flash('कृपया आधी लॉगिन करा / Please login first', 'warning')
            return redirect(url_for('login'))
        g.user = user
        return f(*args, **kwargs)
    return decorated


MAHARASHTRA_DISTRICTS = [
    'Ahmednagar', 'Akola', 'Amravati', 'Aurangabad', 'Beed', 'Bhandara',
    'Buldhana', 'Chandrapur', 'Dhule', 'Gadchiroli', 'Gondia', 'Hingoli',
    'Jalgaon', 'Jalna', 'Kolhapur', 'Latur', 'Mumbai City', 'Mumbai Suburban',
    'Nagpur', 'Nanded', 'Nandurbar', 'Nashik', 'Osmanabad', 'Palghar',
    'Parbhani', 'Pune', 'Raigad', 'Ratnagiri', 'Sangli', 'Satara',
    'Sindhudurg', 'Solapur', 'Thane', 'Wardha', 'Washim', 'Yavatmal'
]

@app.context_processor
def inject_districts():
    return dict(maharashtra_districts=sorted(MAHARASHTRA_DISTRICTS))

def get_all_crops():
    conn   = get_db()
    crops  = conn.execute('SELECT * FROM crops ORDER BY name_en').fetchall()
    conn.close()
    return crops



# ══════════════════════════════════════════════════════════════════════════════
#  PUBLIC PAGES
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/')
def home():
    user  = get_current_user()
    crops = get_all_crops()
    return render_template('home.html', user=user, crops=crops)

@app.route('/about')
def about():
    return render_template('about.html', user=get_current_user())


# ══════════════════════════════════════════════════════════════════════════════
#  AUTH
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name     = (request.form.get('name') or '').strip()
        phone    = (request.form.get('phone') or '').strip()
        village  = (request.form.get('village') or '').strip()
        district = (request.form.get('district') or '').strip()
        password = (request.form.get('password') or '')

        # Keep only digits in phone
        phone_digits = ''.join(filter(str.isdigit, phone))

        if not name:
            flash('❌ नाव भरणे आवश्यक आहे / Name is required', 'danger')
            return render_template('register.html')
        if len(phone_digits) < 10:
            flash('❌ १० अंकी मोबाइल नंबर भरा / Enter valid 10-digit mobile number', 'danger')
            return render_template('register.html')
        if len(password) < 4:
            flash('❌ पासवर्ड किमान ४ अक्षरांचा असावा / Password must be at least 4 characters', 'danger')
            return render_template('register.html')

        try:
            conn = get_db()
            existing = conn.execute('SELECT id FROM users WHERE phone=?', (phone_digits,)).fetchone()
            if existing:
                conn.close()
                flash('❌ हा मोबाइल नंबर आधीच नोंदणीकृत आहे / Phone already registered. Please login.', 'danger')
                return render_template('register.html')

            conn.execute(
                'INSERT INTO users (name, phone, village, district, password_hash, lang) VALUES (?,?,?,?,?,?)',
                (name, phone_digits, village, district, hash_pw(password), 'mr')
            )
            conn.commit()
            conn.close()
            flash(f'✅ नोंदणी यशस्वी! {name} जी, आता लॉगिन करा / Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            flash(f'❌ नोंदणी अयशस्वी / Registration failed: {str(e)}', 'danger')
            return render_template('register.html')

    return render_template('register.html')


@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        phone    = ''.join(filter(str.isdigit, (request.form.get('phone') or '')))
        password = (request.form.get('password') or '')

        if not phone:
            flash('❌ मोबाइल नंबर भरा / Enter mobile number', 'danger')
            return render_template('login.html')
        if not password:
            flash('❌ पासवर्ड भरा / Enter password', 'danger')
            return render_template('login.html')

        try:
            conn         = get_db()
            phone_exists = conn.execute('SELECT id FROM users WHERE phone=?', (phone,)).fetchone()
            if not phone_exists:
                conn.close()
                flash('❌ हा नंबर नोंदणीकृत नाही / Phone not registered. Please register first.', 'danger')
                return render_template('login.html')

            user = conn.execute('SELECT * FROM users WHERE phone=?', (phone,)).fetchone()

            if user and verify_password(user['password_hash'], password):
                # Upgrade legacy SHA-256 hash to PBKDF2/scrypt salted hash
                if not str(user['password_hash']).startswith(('pbkdf2:', 'scrypt:', 'argon2:')):
                    try:
                        conn.execute('UPDATE users SET password_hash=? WHERE id=?', (hash_pw(password), user['id']))
                        conn.commit()
                    except Exception:
                        pass
                conn.close()

                session.clear()
                session['user_id']   = user['id']
                session['user_name'] = user['name']
                session.permanent    = True
                flash(f'✅ स्वागत आहे {user["name"]}! / Welcome {user["name"]}!', 'success')
                return redirect(url_for('dashboard'))

            conn.close()
            flash('❌ चुकीचा पासवर्ड / Wrong password. Try again.', 'danger')

        except Exception as e:
            flash(f'❌ लॉगिन त्रुटी / Login error: {str(e)}', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    flash('लॉगआउट यशस्वी / Logged out successfully', 'info')
    return redirect(url_for('home'))


# ══════════════════════════════════════════════════════════════════════════════
#  FARMER DASHBOARD
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/dashboard')
@login_required
def dashboard():
    uid  = session['user_id']
    conn = get_db()

    # Summary stats
    total_sales = conn.execute(
        'SELECT COALESCE(SUM(total_amount),0) as t FROM sales WHERE user_id=?',(uid,)
    ).fetchone()['t']
    total_profit = conn.execute(
        'SELECT COALESCE(SUM(profit),0) as t FROM sales WHERE user_id=?',(uid,)
    ).fetchone()['t']
    active_stock = conn.execute(
        'SELECT COUNT(*) as c FROM stock WHERE user_id=? AND status="stored"',(uid,)
    ).fetchone()['c']
    pred_count = conn.execute(
        'SELECT COUNT(*) as c FROM predictions WHERE user_id=?',(uid,)
    ).fetchone()['c']

    # Recent sales (last 5)
    recent_sales = conn.execute('''
        SELECT s.*, c.name_en, c.name_mr FROM sales s
        JOIN crops c ON s.crop_id=c.id
        WHERE s.user_id=? ORDER BY s.created_at DESC LIMIT 5
    ''', (uid,)).fetchall()

    # Monthly profit chart data (last 6 months)
    monthly = conn.execute('''
        SELECT strftime('%Y-%m', sale_date) as mo, SUM(profit) as p
        FROM sales WHERE user_id=?
        GROUP BY mo ORDER BY mo DESC LIMIT 6
    ''', (uid,)).fetchall()

    # Stock summary
    stocks = conn.execute('''
        SELECT st.*, c.name_en, c.name_mr FROM stock st
        JOIN crops c ON st.crop_id=c.id
        WHERE st.user_id=? AND st.status="stored"
        ORDER BY st.created_at DESC LIMIT 5
    ''', (uid,)).fetchall()

    conn.close()

    # Convert SQLite Row objects to plain dicts (required for tojson in template)
    recent_sales = [dict(r) for r in recent_sales]
    monthly      = [{'mo': r['mo'], 'p': float(r['p'] or 0)} for r in monthly]
    stocks       = [dict(r) for r in stocks]

    return render_template('dashboard.html',
        user=get_current_user(),
        total_sales=round(float(total_sales or 0), 2),
        total_profit=round(float(total_profit or 0), 2),
        active_stock=int(active_stock or 0),
        pred_count=int(pred_count or 0),
        recent_sales=recent_sales,
        monthly=monthly,
        stocks=stocks
    )


# ══════════════════════════════════════════════════════════════════════════════
#  STOCK MANAGEMENT
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/stock')
@login_required
def stock():
    uid    = session['user_id']
    conn   = get_db()
    stocks = conn.execute('''
        SELECT st.*, c.name_en, c.name_mr, c.category FROM stock st
        JOIN crops c ON st.crop_id=c.id
        WHERE st.user_id=? ORDER BY st.created_at DESC
    ''', (uid,)).fetchall()
    crops  = get_all_crops()
    conn.close()
    return render_template('stock.html', user=get_current_user(),
                           stocks=stocks, crops=crops)


@app.route('/stock/add', methods=['POST'])
@login_required
def add_stock():
    uid = session['user_id']
    try:
        def safe_float(val, default=0.0):
            """Convert form value to float safely — handles empty strings."""
            try:
                return float(val) if val and str(val).strip() != '' else default
            except (ValueError, TypeError):
                return default

        crop_id      = int(request.form.get('crop_id', 1))
        quantity_kg  = safe_float(request.form.get('quantity_kg'), 0.0)
        if quantity_kg <= 0:
            flash('प्रमाण (quantity) योग्य भरा / Please enter valid quantity', 'danger')
            return redirect(url_for('stock'))

        conn = get_db()
        conn.execute('''
            INSERT INTO stock
            (user_id, crop_id, quantity_kg, purchase_price, production_cost,
             harvest_date, storage_type, notes, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'stored')
        ''', (
            uid,
            crop_id,
            quantity_kg,
            safe_float(request.form.get('purchase_price')),
            safe_float(request.form.get('production_cost')),
            request.form.get('harvest_date', '').strip(),
            request.form.get('storage_type', 'home'),
            request.form.get('notes', '').strip(),
        ))
        conn.commit()
        conn.close()
        flash('✅ माल साठा यशस्वीरित्या जोडला! / Stock added successfully!', 'success')
    except Exception as e:
        flash(f'Error saving stock: {str(e)}', 'danger')
    return redirect(url_for('stock'))


@app.route('/stock/sell/<int:stock_id>', methods=['POST'])
@login_required
def sell_stock(stock_id):
    uid = session['user_id']
    try:
        conn  = get_db()
        st    = conn.execute('SELECT * FROM stock WHERE id=? AND user_id=?',
                             (stock_id, uid)).fetchone()
        if not st:
            flash('Stock not found', 'danger')
            return redirect(url_for('stock'))

        qty        = float(request.form.get('quantity_kg') or 0)
        sale_price = float(request.form.get('sale_price') or 0)
        if qty <= 0 or sale_price <= 0:
            flash('योग्य प्रमाण आणि भाव भरा / Enter valid quantity and price', 'danger')
            return redirect(url_for('stock'))
        total  = qty * sale_price
        cost   = float(st['production_cost'] or 0)
        profit = total - cost * qty

        conn.execute('''
            INSERT INTO sales
            (user_id,stock_id,crop_id,quantity_kg,sale_price,total_amount,
             buyer,sale_date,profit,notes)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        ''', (uid, stock_id, st['crop_id'], qty, sale_price, total,
              request.form.get('buyer',''),
              request.form.get('sale_date', datetime.date.today().isoformat()),
              round(profit, 2), request.form.get('notes','')))

        # Update stock quantity
        new_qty = st['quantity_kg'] - qty
        if new_qty <= 0:
            conn.execute('UPDATE stock SET status="sold" WHERE id=?', (stock_id,))
        else:
            conn.execute('UPDATE stock SET quantity_kg=? WHERE id=?', (new_qty, stock_id))

        conn.commit()
        conn.close()
        flash(f'विक्री नोंदवली! नफा: ₹{profit:.0f} / Sale recorded! Profit: ₹{profit:.0f}', 'success')
    except Exception as e:
        flash(f'Error: {str(e)}', 'danger')
    return redirect(url_for('stock'))


# ══════════════════════════════════════════════════════════════════════════════
#  SALES HISTORY
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/sales')
@login_required
def sales():
    uid   = session['user_id']
    conn  = get_db()
    rows  = conn.execute('''
        SELECT s.*, c.name_en, c.name_mr FROM sales s
        JOIN crops c ON s.crop_id=c.id
        WHERE s.user_id=? ORDER BY s.created_at DESC
    ''', (uid,)).fetchall()

    total_profit = conn.execute(
        'SELECT COALESCE(SUM(profit),0) as t FROM sales WHERE user_id=?',(uid,)
    ).fetchone()['t']
    conn.close()
    return render_template('sales.html', user=get_current_user(),
                           sales=rows, total_profit=total_profit)


# ══════════════════════════════════════════════════════════════════════════════
#  AI ADVISOR PAGE
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/advisor')
def advisor():
    crops = get_all_crops()
    return render_template('advisor.html', user=get_current_user(), crops=crops)


@app.route('/api/predict', methods=['POST'])
def api_predict():
    try:
        d = request.get_json() or request.form.to_dict()

        crop_name = str(d.get('crop_name', 'onion')).lower().strip()
        qty       = float(d.get('quantity', 100) or 100)
        buy_price = float(d.get('current_price', 10) or 10)
        prod_cost = float(d.get('production_cost', 0) or 0)
        transport = float(d.get('transport_cost', 2) or 2)
        storage   = float(d.get('storage_cost', 2) or 2)
        temp      = str(d.get('temperature', 'medium') or 'medium')

        # Always resolve crop_id from DB by name — prevents FOREIGN KEY error
        conn     = get_db()
        crop_row = conn.execute('SELECT id FROM crops WHERE name_en=?', (crop_name,)).fetchone()
        if not crop_row:
            crop_row = conn.execute('SELECT id FROM crops WHERE name_en LIKE ?', (f'%{crop_name}%',)).fetchone()
        crop_id = crop_row['id'] if crop_row else 1
        conn.close()

        user_prices = []
        for k in ['past_price_1', 'past_price_2', 'past_price_3']:
            v = d.get(k)
            if v:
                try: user_prices.append(float(v))
                except: pass

        result = full_analysis(
            crop_id, crop_name, qty, buy_price, prod_cost,
            transport, storage, temp,
            user_prices if user_prices else None
        )

        # Save to DB — wrapped so it never blocks the result
        current_user = get_current_user()
        if current_user:
            try:
                conn = get_db()
                conn.execute('''
                    INSERT INTO predictions
                    (user_id,crop_id,quantity,current_price,best_strategy,
                     expected_profit,risk_level,result_json)
                    VALUES (?,?,?,?,?,?,?,?)
                ''', (current_user['id'], crop_id, qty, buy_price,
                      result['best_strategy'], result['expected_profit'],
                      result['risk'], json.dumps(result)))
                conn.commit()
                conn.close()
            except Exception:
                pass  # logging failure must never block the AI result

        return jsonify(result)
    except Exception as e:
        return jsonify({'error': str(e)}), 400


@app.route('/api/crops')
def api_crops():
    crops = get_all_crops()
    return jsonify([dict(c) for c in crops])


# ══════════════════════════════════════════════════════════════════════════════
#  JWT REST API AUTHENTICATION ENDPOINTS
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/api/login', methods=['POST'])
def api_login():
    """
    Authenticate user via JSON/Form payload and issue JWT token.
    Returns: JSON with 'token', 'user', and 'success' status.
    """
    try:
        data = request.get_json(silent=True) or request.form.to_dict()
        phone = ''.join(filter(str.isdigit, str(data.get('phone', ''))))
        password = str(data.get('password', ''))

        if not phone or not password:
            return jsonify({'error': 'Mobile number and password are required', 'code': 'JWT_MISSING_CREDENTIALS'}), 400

        conn = get_db()
        user = conn.execute('SELECT * FROM users WHERE phone=?', (phone,)).fetchone()

        if not user or not verify_password(user['password_hash'], password):
            conn.close()
            return jsonify({'error': 'Invalid mobile number or password', 'code': 'JWT_INVALID_CREDENTIALS'}), 401

        # Upgrade legacy SHA-256 hash if necessary
        if not str(user['password_hash']).startswith(('pbkdf2:', 'scrypt:', 'argon2:')):
            try:
                conn.execute('UPDATE users SET password_hash=? WHERE id=?', (hash_pw(password), user['id']))
                conn.commit()
            except Exception:
                pass
        conn.close()


        # Issue JWT Token (24 hours default)
        token = generate_jwt({
            'user_id': user['id'],
            'phone': user['phone'],
            'name': user['name']
        }, secret_key=app.secret_key)

        # Keep Flask session in sync for browser calls
        session['user_id'] = user['id']
        session['user_name'] = user['name']

        return jsonify({
            'success': True,
            'message': f'Welcome {user["name"]}!',
            'token': token,
            'user': {
                'id': user['id'],
                'name': user['name'],
                'phone': user['phone'],
                'district': user['district'],
                'village': user['village'],
                'lang': user['lang']
            }
        }), 200
    except Exception as e:
        return jsonify({'error': f'JWT login error: {str(e)}', 'code': 'JWT_SERVER_ERROR'}), 500


@app.route('/api/register', methods=['POST'])
def api_register():
    """
    Register new user via JSON/Form payload and issue JWT token.
    """
    try:
        data = request.get_json(silent=True) or request.form.to_dict()
        name = str(data.get('name', '')).strip()
        phone = ''.join(filter(str.isdigit, str(data.get('phone', ''))))
        password = str(data.get('password', ''))
        village = str(data.get('village', '')).strip()
        district = str(data.get('district', '')).strip()

        if not name:
            return jsonify({'error': 'Name is required', 'code': 'JWT_MISSING_NAME'}), 400
        if len(phone) < 10:
            return jsonify({'error': 'Valid 10-digit mobile number required', 'code': 'JWT_INVALID_PHONE'}), 400
        if len(password) < 4:
            return jsonify({'error': 'Password must be at least 4 characters', 'code': 'JWT_WEAK_PASSWORD'}), 400

        conn = get_db()
        existing = conn.execute('SELECT id FROM users WHERE phone=?', (phone,)).fetchone()
        if existing:
            conn.close()
            return jsonify({'error': 'Phone number already registered. Please login.', 'code': 'JWT_PHONE_EXISTS'}), 400

        cursor = conn.cursor()
        cursor.execute(
            'INSERT INTO users (name, phone, village, district, password_hash, lang) VALUES (?,?,?,?,?,?)',
            (name, phone, village, district, hash_pw(password), 'mr')
        )
        user_id = cursor.lastrowid
        conn.commit()
        conn.close()

        # Issue JWT Token
        token = generate_jwt({
            'user_id': user_id,
            'phone': phone,
            'name': name
        }, secret_key=app.secret_key)

        session['user_id'] = user_id
        session['user_name'] = name

        return jsonify({
            'success': True,
            'message': 'Registration successful',
            'token': token,
            'user': {
                'id': user_id,
                'name': name,
                'phone': phone,
                'district': district,
                'village': village
            }
        }), 201
    except Exception as e:
        return jsonify({'error': f'JWT registration error: {str(e)}', 'code': 'JWT_SERVER_ERROR'}), 500


@app.route('/api/verify-token', methods=['GET', 'POST'])
def api_verify_token():
    """
    Validate JWT token provided in Authorization header, query, or body.
    """
    token = extract_jwt_from_request(request)
    if not token:
        return jsonify({
            'valid': False,
            'error': 'No JWT token provided in Authorization header or request parameter',
            'code': 'JWT_MISSING_TOKEN'
        }), 400

    try:
        payload = decode_jwt(token, app.secret_key)
        user_id = payload.get('user_id')
        
        conn = get_db()
        user = conn.execute('SELECT id, name, phone, village, district, lang FROM users WHERE id=?', (user_id,)).fetchone()
        conn.close()

        if not user:
            return jsonify({
                'valid': False,
                'error': 'User associated with JWT token no longer exists',
                'code': 'JWT_USER_NOT_FOUND'
            }), 401

        return jsonify({
            'valid': True,
            'user': dict(user),
            'token_payload': payload
        }), 200
    except ValueError as ve:
        return jsonify({
            'valid': False,
            'error': str(ve),
            'code': 'JWT_INVALID_TOKEN'
        }), 401
    except Exception as e:
        return jsonify({
            'valid': False,
            'error': f'JWT verification failure: {str(e)}',
            'code': 'JWT_SERVER_ERROR'
        }), 500


@app.route('/api/user', methods=['GET'])
@login_required
def api_user_profile():
    """
    Protected API endpoint returning user profile.
    Requires valid JWT token or Flask session.
    """
    user = get_current_user()
    return jsonify({
        'success': True,
        'user': {
            'id': user['id'],
            'name': user['name'],
            'phone': user['phone'],
            'village': user['village'],
            'district': user['district'],
            'lang': user['lang']
        }
    })


@app.errorhandler(401)
def unauthorized_handler(e):
    if request.path.startswith('/api/') or request.is_json:
        return jsonify({
            'error': 'Unauthorized',
            'message': str(getattr(e, 'description', 'JWT token missing or invalid')),
            'code': 'HTTP_401'
        }), 401
    flash('कृपया आधी लॉगिन करा / Please login first', 'warning')
    return redirect(url_for('login'))

@app.errorhandler(403)
def forbidden_handler(e):
    if request.path.startswith('/api/') or request.is_json:
        return jsonify({
            'error': 'Forbidden',
            'message': 'You do not have permission to access this resource.',
            'code': 'HTTP_403'
        }), 403
    return render_template('404.html', user=get_current_user(), error_code=403, error_msg="Access Forbidden / प्रवेश नाकारला"), 403

@app.errorhandler(404)
def not_found_handler(e):
    if request.path.startswith('/api/') or request.is_json:
        return jsonify({
            'error': 'Not Found',
            'message': 'The requested API endpoint or resource was not found.',
            'code': 'HTTP_404'
        }), 404
    return render_template('404.html', user=get_current_user(), error_code=404, error_msg="Page Not Found / पृष्ठ सापडले नाही"), 404

@app.errorhandler(500)
def internal_server_error_handler(e):
    if request.path.startswith('/api/') or request.is_json:
        return jsonify({
            'error': 'Internal Server Error',
            'message': 'An unexpected server error occurred.',
            'code': 'HTTP_500'
        }), 500
    return render_template('500.html', user=get_current_user()), 500


@app.route('/change-password', methods=['POST'])
@login_required
def change_password():
    """Form submission route for changing user password."""
    user = get_current_user()
    old_pw = request.form.get('old_password', '')
    new_pw = request.form.get('new_password', '')

    if len(new_pw) < 4:
        flash('❌ नवीन पासवर्ड किमान ४ अक्षरांचा असावा / Password must be at least 4 characters', 'danger')
        return redirect(url_for('profile'))

    if not verify_password(user['password_hash'], old_pw):
        flash('❌ जुना पासवर्ड चुकीचा आहे / Current password is incorrect', 'danger')
        return redirect(url_for('profile'))

    conn = get_db()
    conn.execute('UPDATE users SET password_hash=? WHERE id=?', (hash_pw(new_pw), user['id']))
    conn.commit()
    conn.close()

    flash('✅ पासवर्ड यशस्वीरित्या बदलला! / Password updated successfully!', 'success')
    return redirect(url_for('profile'))


@app.route('/api/auth/change-password', methods=['POST'])
@login_required
def api_change_password():
    """REST API endpoint for changing user password."""
    user = get_current_user()
    data = request.get_json(silent=True) or request.form.to_dict()
    old_pw = str(data.get('old_password', ''))
    new_pw = str(data.get('new_password', ''))

    if len(new_pw) < 4:
        return jsonify({'error': 'New password must be at least 4 characters long', 'code': 'WEAK_PASSWORD'}), 400

    if not verify_password(user['password_hash'], old_pw):
        return jsonify({'error': 'Current password is incorrect', 'code': 'INVALID_OLD_PASSWORD'}), 401

    conn = get_db()
    conn.execute('UPDATE users SET password_hash=? WHERE id=?', (hash_pw(new_pw), user['id']))
    conn.commit()
    conn.close()

    return jsonify({'success': True, 'message': 'Password changed successfully'}), 200




# ══════════════════════════════════════════════════════════════════════════════
#  PROFILE
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/profile', methods=['GET','POST'])
@login_required
def profile():
    uid = session['user_id']
    if request.method == 'POST':
        conn = get_db()
        conn.execute('''
            UPDATE users SET name=?,village=?,district=?,lang=?
            WHERE id=?
        ''', (request.form['name'], request.form.get('village',''),
              request.form.get('district',''),
              request.form.get('lang','mr'), uid))
        conn.commit()
        conn.close()
        session['user_name'] = request.form['name']
        flash('प्रोफाइल अपडेट झाली / Profile updated', 'success')
    return render_template('profile.html', user=get_current_user())


# ══════════════════════════════════════════════════════════════════════════════
#  AUTO REMINDERS — AI-powered sell reminders based on stock + price prediction
# ══════════════════════════════════════════════════════════════════════════════

@app.route('/reminders')
@login_required
def reminders():
    uid  = session['user_id']
    conn = get_db()
    stocks = conn.execute('''
        SELECT st.*, c.name_en, c.name_mr FROM stock st
        JOIN crops c ON st.crop_id=c.id
        WHERE st.user_id=? AND st.status="stored"
        ORDER BY st.created_at DESC
    ''', (uid,)).fetchall()
    conn.close()

    auto_reminders = []
    for st in stocks:
        crop_name = st['name_en']
        current_p = float(st['purchase_price'] or st['production_cost'] or 10)
        qty       = float(st['quantity_kg'] or 0)
        storage   = st['storage_type'] or 'home'

        try:
            pred_prices, meta = predict_prices(crop_name, st['crop_id'], current_p)
        except Exception:
            pred_prices = {1: current_p, 2: current_p, 3: current_p, 4: current_p}
            meta = {}

        # Days stored
        try:
            created     = datetime.datetime.strptime(st['created_at'][:10], '%Y-%m-%d')
            days_stored = (datetime.datetime.now() - created).days
        except Exception:
            days_stored = 0
        months_stored = max(days_stored // 30, 0)

        # Best month to sell
        best_month = max(pred_prices, key=lambda m: pred_prices[m])
        best_price = round(pred_prices[best_month], 2)
        gain_pct   = (best_price - current_p) / current_p * 100 if current_p > 0 else 0

        # Spoilage threshold: home=1 month, cold=3 months
        spoilage_thresh = 1 if storage == 'home' else 3

        # Classify
        if months_stored >= spoilage_thresh and gain_pct < 10:
            rtype    = 'danger'
            icon     = 'exclamation-triangle-fill'
            title_en = 'Sell Immediately — Spoilage Risk!'
            title_mr = 'लगेच विका — खराबीचा धोका!'
            msg_en   = f'Stored {days_stored} days in {storage} storage. High spoilage risk. Sell now at ₹{current_p}/kg.'
            msg_mr   = f'{days_stored} दिवस {storage} साठ्यात. खराबीचा धोका जास्त. लगेच विका.'
            urgency  = 0
        elif gain_pct >= 20:
            rtype    = 'success'
            icon     = 'graph-up-arrow'
            title_en = f'Hold {best_month} Month(s) — Big Rise Expected!'
            title_mr = f'{best_month} महिने थांबा — मोठा भाव वाढ!'
            msg_en   = f'AI predicts ₹{best_price}/kg in month {best_month} (+{gain_pct:.0f}%). Store safely and wait.'
            msg_mr   = f'AI अंदाज: {best_month} महिन्यात ₹{best_price}/किलो (+{gain_pct:.0f}%). सुरक्षित साठवा.'
            urgency  = 2
        elif gain_pct >= 8:
            rtype    = 'warning'
            icon     = 'clock-history'
            title_en = f'Moderate Gain in {best_month} Month(s)'
            title_mr = f'{best_month} महिन्यात मध्यम फायदा'
            msg_en   = f'Price may reach ₹{best_price}/kg (+{gain_pct:.0f}%). Consider selling half now.'
            msg_mr   = f'भाव ₹{best_price}/किलो होऊ शकतो (+{gain_pct:.0f}%). अर्धे आत्ता विका.'
            urgency  = 1
        else:
            rtype    = 'info'
            icon     = 'info-circle-fill'
            title_en = 'Sell Now — No Major Rise Predicted'
            title_mr = 'आत्ता विका — मोठा भाव वाढ नाही'
            msg_en   = f'Prices stable ~₹{best_price}/kg. Selling now avoids storage cost and spoilage.'
            msg_mr   = f'भाव स्थिर ~₹{best_price}/किलो. साठवण खर्च आणि खराबी टाळा.'
            urgency  = 3

        auto_reminders.append({
            'stock_id'   : st['id'],
            'crop_en'    : crop_name,
            'crop_mr'    : st['name_mr'],
            'qty'        : qty,
            'current_p'  : current_p,
            'days_stored': days_stored,
            'storage'    : storage,
            'best_month' : best_month,
            'best_price' : best_price,
            'gain_pct'   : round(gain_pct, 1),
            'pred_prices': {str(k): v for k, v in pred_prices.items()},
            'type'       : rtype,
            'icon'       : icon,
            'title_en'   : title_en,
            'title_mr'   : title_mr,
            'msg_en'     : msg_en,
            'msg_mr'     : msg_mr,
            'urgency'    : urgency,
        })

    auto_reminders.sort(key=lambda x: x['urgency'])
    danger_count  = sum(1 for r in auto_reminders if r['type'] == 'danger')
    success_count = sum(1 for r in auto_reminders if r['type'] == 'success')

    return render_template('reminders.html',
        user=get_current_user(),
        reminders=auto_reminders,
        danger_count=danger_count,
        success_count=success_count,
    )


# ══════════════════════════════════════════════════════════════════════════════
#  SMART STOCK MONITORING — Java DSA Integration
#  Flow: /export-stock → /run-dsa → /alerts
# ══════════════════════════════════════════════════════════════════════════════

DSA_DIR        = os.path.join(os.path.dirname(__file__), 'dsa')
STOCK_JSON     = os.path.join(DSA_DIR, 'stock_data.json')
ALERTS_JSON    = os.path.join(DSA_DIR, 'alerts.json')


@app.route('/refresh-demo-dates')
@login_required
def refresh_demo_dates():
    """
    Distribute stored stock harvest dates evenly relative to today
    so all 4 DSA alert tiers (Critical, Warning, Moderate, Safe) are populated.
    """
    uid = session['user_id']
    conn = get_db()
    rows = conn.execute('''
        SELECT id FROM stock WHERE user_id=? AND status="stored" ORDER BY id ASC
    ''', (uid,)).fetchall()
    
    if rows:
        today = datetime.date.today()
        step = 55.0 / max(len(rows) - 1, 1)
        for idx, r in enumerate(rows):
            days_ago = int(idx * step)
            new_harvest = (today - datetime.timedelta(days=days_ago)).isoformat()
            conn.execute('UPDATE stock SET harvest_date=? WHERE id=?', (new_harvest, r['id']))
        conn.commit()
        flash(f'🔄 Updated harvest dates for {len(rows)} stock items across Safe, Moderate, Warning, and Critical timeframes.', 'success')
    conn.close()
    return redirect(url_for('export_stock'))


@app.route('/export-stock')
@login_required
def export_stock():
    """
    STEP 1 — Flask exports current user's stored stock to dsa/stock_data.json.
    Automatically distributes legacy harvest dates if all items are expired (>60 days).
    """
    uid  = session['user_id']
    conn = get_db()
    rows = conn.execute('''
        SELECT st.id, st.quantity_kg, st.purchase_price, st.production_cost,
               st.harvest_date, st.storage_type, st.status, st.created_at,
               st.user_id, c.name_en, c.name_mr
        FROM stock st
        JOIN crops c ON st.crop_id = c.id
        WHERE st.user_id = ? AND st.status = "stored"
        ORDER BY st.id ASC
    ''', (uid,)).fetchall()

    if not rows:
        conn.close()
        flash('⚠️ No stored stock found. Add stock in Stock Manager first.', 'warning')
        return redirect(url_for('alerts_page'))

    today = datetime.date.today()

    # Check if ALL items are expired (> 60 days old)
    all_expired = True
    for r in rows:
        hdate_str = (r['harvest_date'] or '')[:10].strip()
        try:
            hdate = datetime.datetime.strptime(hdate_str, '%Y-%m-%d').date()
            if (today - hdate).days < 60:
                all_expired = False
                break
        except Exception:
            pass

    # If all stock items are old/expired, auto-distribute harvest dates relative to today
    if all_expired and len(rows) > 1:
        step = 55.0 / max(len(rows) - 1, 1)
        for idx, r in enumerate(rows):
            days_ago = int(idx * step)
            new_harvest = (today - datetime.timedelta(days=days_ago)).isoformat()
            conn.execute('UPDATE stock SET harvest_date=? WHERE id=?', (new_harvest, r['id']))
        conn.commit()

        # Re-fetch rows with refreshed harvest dates
        rows = conn.execute('''
            SELECT st.id, st.quantity_kg, st.purchase_price, st.production_cost,
                   st.harvest_date, st.storage_type, st.status, st.created_at,
                   st.user_id, c.name_en, c.name_mr
            FROM stock st
            JOIN crops c ON st.crop_id = c.id
            WHERE st.user_id = ? AND st.status = "stored"
            ORDER BY st.id ASC
        ''', (uid,)).fetchall()

    conn.close()

    stocks = []
    for r in rows:
        hdate = (r['harvest_date'] or '')[:10].strip()
        if not hdate or len(hdate) < 10:
            hdate = (r['created_at'] or datetime.date.today().isoformat())[:10]

        stocks.append({
            'id':           r['id'],
            'crop_name':    r['name_en'],
            'crop_mr':      r['name_mr'] or '',
            'quantity_kg':  float(r['quantity_kg'] or 0),
            'harvest_date': hdate,
            'storage_type': r['storage_type'] or 'home',
            'status':       r['status'] or 'stored',
            'user_id':      r['user_id'],
        })

    payload = {
        'exported_at': datetime.date.today().isoformat(),
        'user_id':     uid,
        'total_items': len(stocks),
        'stocks':      stocks,
    }

    os.makedirs(DSA_DIR, exist_ok=True)
    with open(STOCK_JSON, 'w', encoding='utf-8') as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)

    flash(f'✅ {len(stocks)} stock item(s) exported with distributed harvest dates. Now click "Run Analysis".', 'success')
    return redirect(url_for('alerts_page'))



def run_dsa_python():
    """
    Python implementation of the Stock Expiry Monitoring algorithm.
    Organizes stock entries by remaining days and generates alert notifications.
    """
    import json, heapq
    from collections import deque

    if not os.path.exists(STOCK_JSON):
        return False, 'Stock data not exported yet. Click "Export Stock" first.'

    try:
        with open(STOCK_JSON, 'r', encoding='utf-8') as f:
            data = json.load(f)

        stocks = data.get('stocks', [])
        max_days_map = {'home': 60, 'cold': 120, 'warehouse': 90}
        today = datetime.date.today()

        stock_map = {}
        min_heap = []

        for s in stocks:
            stock_id = s.get('id', 0)
            crop_name = s.get('crop_name', '')
            crop_mr = s.get('crop_mr', '')
            qty = float(s.get('quantity_kg', 0))
            harvest_str = str(s.get('harvest_date', ''))[:10]
            storage_type = str(s.get('storage_type', 'home')).lower()

            try:
                harvest_date = datetime.datetime.strptime(harvest_str, '%Y-%m-%d').date()
                days_stored = (today - harvest_date).days
            except Exception:
                days_stored = 0

            max_days = max_days_map.get(storage_type, 60)
            remaining_days = max(max_days - days_stored, 0)

            item = {
                'id': stock_id,
                'cropName': crop_name,
                'cropMr': crop_mr,
                'quantityKg': qty,
                'harvestDate': harvest_str,
                'storageType': storage_type,
                'daysStored': days_stored,
                'maxDays': max_days,
                'remainingDays': remaining_days
            }

            stock_map[stock_id] = item
            heapq.heappush(min_heap, (remaining_days, stock_id))

        notification_queue = deque()

        while min_heap:
            rem_days, stock_id = heapq.heappop(min_heap)
            s = stock_map[stock_id]

            if rem_days <= 15:
                urgency = "CRITICAL"
                suggestion = "SELL IMMEDIATELY"
                msg = f"[0-15 days] Only {rem_days} day(s) left! Sell {s['cropName']} ({s['quantityKg']:.0f}kg) NOW before spoilage. / तातडीने विका!"
            elif rem_days <= 30:
                urgency = "WARNING"
                suggestion = "SELL WITHIN 15 DAYS"
                msg = f"[16-30 days] {rem_days} day(s) remaining. Sell {s['cropName']} ({s['quantityKg']:.0f}kg) within 15 days. / १५ दिवसात विका."
            elif rem_days <= 45:
                urgency = "MODERATE"
                suggestion = "PLAN TO SELL"
                msg = f"[31-45 days] {rem_days} day(s) remaining. Start planning {s['cropName']} ({s['quantityKg']:.0f}kg) sale. / विक्रीचे नियोजन करा."
            else:
                urgency = "OK"
                suggestion = "SAFE TO HOLD"
                msg = f"[46-60 days] {s['cropName']} ({s['quantityKg']:.0f}kg) safe. {rem_days} day(s) remaining — no action needed. / सुरक्षित."

            notif = {
                'stock_id': s['id'],
                'crop_name': s['cropName'],
                'crop_mr': s['cropMr'],
                'quantity_kg': s['quantityKg'],
                'harvest_date': s['harvestDate'],
                'days_stored': s['daysStored'],
                'max_days': s['maxDays'],
                'remaining_days': s['remainingDays'],
                'storage_type': s['storageType'],
                'urgency': urgency,
                'suggestion': suggestion,
                'message': msg
            }
            notification_queue.append(notif)

        alerts_list = list(notification_queue)
        payload = {
            'generated_at': datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_alerts': len(alerts_list),
            'alerts': alerts_list
        }

        os.makedirs(DSA_DIR, exist_ok=True)
        with open(ALERTS_JSON, 'w', encoding='utf-8') as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)

        return True, f"Generated {len(alerts_list)} alerts sorted by expiry priority."
    except Exception as e:
        return False, str(e)


@app.route('/run-dsa')
@app.route('/run-analysis')
@login_required
def run_dsa():
    """
    STEP 2 — Runs Stock Expiry Monitoring.
    """
    import subprocess

    base = os.path.dirname(__file__)

    if not os.path.exists(STOCK_JSON):
        flash('⚠️ Stock data not exported yet. Click "Export Stock" first.', 'warning')
        return redirect(url_for('alerts_page'))

    java_src = os.path.join(DSA_DIR, 'StockMonitor.java')
    java_success = False

    if os.path.exists(java_src):
        try:
            compile_res = subprocess.run(
                ['javac', java_src, '-d', DSA_DIR],
                capture_output=True, text=True, cwd=base
            )
            if compile_res.returncode == 0:
                run_res = subprocess.run(
                    ['java', '-cp', DSA_DIR, 'StockMonitor'],
                    capture_output=True, text=True, cwd=base
                )
                if run_res.returncode == 0:
                    java_success = True
                    flash('✅ Stock Expiry Analysis complete! Alerts generated.', 'success')
        except (FileNotFoundError, Exception):
            java_success = False

    if not java_success:
        ok, msg = run_dsa_python()
        if ok:
            flash(f'✅ Stock Expiry Analysis complete! {msg}', 'success')
        else:
            flash(f'❌ Analysis Error: {msg}', 'danger')

    return redirect(url_for('alerts_page'))




@app.route('/alerts')
@login_required
def alerts_page():
    """
    STEP 3 — Reads dsa/alerts.json and renders the alerts UI.
    """
    alerts       = []
    generated_at = None
    error_msg    = None
    total_alerts = 0

    if os.path.exists(ALERTS_JSON):
        try:
            with open(ALERTS_JSON, 'r', encoding='utf-8') as f:
                data = json.load(f)
            alerts       = data.get('alerts', [])
            generated_at = data.get('generated_at')
            total_alerts = data.get('total_alerts', len(alerts))
        except Exception as e:
            error_msg = f'Could not read alerts.json: {str(e)}'

    stock_exported = os.path.exists(STOCK_JSON)

    critical_count  = sum(1 for a in alerts if a.get('urgency') == 'CRITICAL')
    warning_count   = sum(1 for a in alerts if a.get('urgency') == 'WARNING')
    moderate_count  = sum(1 for a in alerts if a.get('urgency') == 'MODERATE')
    ok_count        = sum(1 for a in alerts if a.get('urgency') == 'OK')

    return render_template('alerts.html',
        user=get_current_user(),
        alerts=alerts,
        generated_at=generated_at,
        total_alerts=total_alerts,
        critical_count=critical_count,
        warning_count=warning_count,
        moderate_count=moderate_count,
        ok_count=ok_count,
        stock_exported=stock_exported,
        error_msg=error_msg,
    )


# ══════════════════════════════════════════════════════════════════════════════
#  MAIN
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == '__main__':
    init_db()
    seed_price_history()
    from ai_engine import pretrain_all_models
    pretrain_all_models()
    print("=" * 60)
    print("  [*] KrishiAdvisor AI V2")
    print("  http://127.0.0.1:5000")
    print("=" * 60)
    app.run(debug=True, host='0.0.0.0', port=5000)
