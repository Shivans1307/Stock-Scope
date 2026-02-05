import sys
import os
import subprocess


# Quick bootstrap: if Flask isn't installed in the current interpreter,
# try to install requirements (or Flask) and re-exec this script so
# the user can run `python app.py` directly without manual venv setup.
def _ensure_flask_installed():
    try:
        import flask  # noqa: F401
        return
    except ModuleNotFoundError:
        print('\n[bootstrap] Flask not found in this Python environment.')
        # locate a requirements.txt near this file
        base = os.path.abspath(os.path.dirname(__file__))
        candidates = [
            os.path.join(base, 'requirements.txt'),
            os.path.join(os.path.dirname(base), 'requirements.txt'),
            os.path.join(os.path.dirname(os.path.dirname(base)), 'requirements.txt')
        ]
        req = None
        for c in candidates:
            if os.path.isfile(c):
                req = c
                break

        try:
            if req:
                print(f"[bootstrap] Installing from requirements: {req}")
                cmd = [sys.executable, '-m', 'pip', 'install', '-r', req]
            else:
                print('[bootstrap] requirements.txt not found; installing Flask directly')
                cmd = [sys.executable, '-m', 'pip', 'install', 'Flask']

            subprocess.check_call(cmd)
        except subprocess.CalledProcessError as e:
            print('[bootstrap] Failed to install packages automatically:', e)
            print('[bootstrap] Please install dependencies manually, e.g.:')
            if req:
                print(f'    {sys.executable} -m pip install -r "{req}"')
            else:
                print(f'    {sys.executable} -m pip install Flask')
            sys.exit(1)

        # re-exec the current Python process so newly installed packages are available
        print('[bootstrap] Installation complete — restarting the process...\n')
        os.execv(sys.executable, [sys.executable] + sys.argv)


_ensure_flask_installed()

from flask import Flask, render_template, request, redirect, url_for, session, jsonify, flash
from datetime import datetime
from functools import wraps
from decimal import Decimal
import uuid
import os
import json
from werkzeug.middleware.proxy_fix import ProxyFix

app = Flask(__name__)
app.secret_key = os.environ.get('FLASK_SECRET_KEY', 'your-secret-key-change-this-in-production')

# Fix for running behind reverse proxy (AWS load balancer)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

# ==================== LOCAL STORAGE CLASS ====================
class LocalStorage:
    """Local JSON-based storage for localhost testing"""
    
    def __init__(self, data_file='trading_data.json'):
        self.data_file = data_file
        self.data = self._load_data()
    
    def _load_data(self):
        """Load data from JSON file"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r') as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading data file: {e}")
                return self._init_default_data()
        return self._init_default_data()
    
    def _init_default_data(self):
        """Initialize default data structure"""
        return {
            'users': {},
            'portfolios': {},
            'transactions': {},
            'admin_settings': {}
        }
    
    def _save_data(self):
        """Save data to JSON file"""
        try:
            with open(self.data_file, 'w') as f:
                # Convert Decimals to strings for JSON serialization
                data_to_save = json.loads(json.dumps(self.data, default=str))
                json.dump(data_to_save, f, indent=2)
        except Exception as e:
            print(f"Error saving data: {e}")
    
    def create_user(self, username, password, email=''):
        """Create a new user"""
        if username in self.data['users']:
            return False
        
        self.data['users'][username] = {
            'username': username,
            'password': password,  # In production, hash this!
            'email': email,
            'balance': 100000.0,  # Starting balance
            'created_at': datetime.now().isoformat()
        }
        self.data['portfolios'][username] = {}
        self.data['transactions'][username] = []
        self._save_data()
        print(f"User {username} created in local storage")
        return True
    
    def get_user(self, username):
        """Get user data"""
        if username in self.data['users']:
            user = self.data['users'][username]
            return {
                'username': user['username'],
                'email': user.get('email', ''),
                'balance': Decimal(str(user.get('balance', 100000.0))),
                'password': user.get('password', '')
            }
        return None
    
    def authenticate_user(self, username, password):
        """Authenticate user"""
        if username in self.data['users']:
            stored_pwd = self.data['users'][username].get('password', '')
            return stored_pwd == password
        return False
    
    def get_portfolio(self, username):
        """Get user's portfolio"""
        if username in self.data['portfolios']:
            portfolio = self.data['portfolios'][username]
            # Convert string values back to proper types
            result = {}
            for symbol, data in portfolio.items():
                result[symbol] = {
                    'quantity': int(data.get('quantity', 0)),
                    'avg_price': Decimal(str(data.get('avg_price', '0')))
                }
            return result
        return {}
    
    def add_to_portfolio(self, username, symbol, quantity, price):
        """Add stock to portfolio"""
        if username not in self.data['portfolios']:
            self.data['portfolios'][username] = {}
        
        quantity = int(quantity)
        price = Decimal(str(price))
        
        if symbol in self.data['portfolios'][username]:
            existing = self.data['portfolios'][username][symbol]
            existing_qty = int(existing['quantity'])
            existing_price = Decimal(str(existing['avg_price']))
            
            # Calculate weighted average
            total_cost = (existing_qty * existing_price) + (quantity * price)
            new_qty = existing_qty + quantity
            new_avg = total_cost / new_qty
            
            self.data['portfolios'][username][symbol] = {
                'quantity': new_qty,
                'avg_price': float(new_avg)
            }
        else:
            self.data['portfolios'][username][symbol] = {
                'quantity': quantity,
                'avg_price': float(price)
            }
        
        self._save_data()
    
    def remove_from_portfolio(self, username, symbol, quantity):
        """Remove stock from portfolio"""
        if username in self.data['portfolios'] and symbol in self.data['portfolios'][username]:
            existing_qty = int(self.data['portfolios'][username][symbol]['quantity'])
            new_qty = existing_qty - int(quantity)
            
            if new_qty <= 0:
                del self.data['portfolios'][username][symbol]
            else:
                self.data['portfolios'][username][symbol]['quantity'] = new_qty
            
            self._save_data()
    
    def get_transactions(self, username):
        """Get user's transactions"""
        if username in self.data['transactions']:
            transactions = self.data['transactions'][username]
            result = []
            for tx in transactions:
                quantity = int(tx.get('quantity', 0))
                price = Decimal(str(tx.get('price', '0')))
                result.append({
                    'id': tx.get('id'),
                    'symbol': tx.get('symbol'),
                    'type': tx.get('type'),
                    'quantity': quantity,
                    'price': price,
                    'total': float(quantity * price),
                    'timestamp': tx.get('timestamp')
                })
            return result
        return []
    
    def add_transaction(self, username, tx_type, symbol, quantity, price):
        """Add a transaction"""
        if username not in self.data['transactions']:
            self.data['transactions'][username] = []
        
        tx_id = f"tx_{datetime.now().timestamp()}"
        transaction = {
            'id': tx_id,
            'symbol': symbol,
            'type': tx_type,
            'quantity': int(quantity),
            'price': float(price),
            'timestamp': datetime.now().isoformat()
        }
        self.data['transactions'][username].append(transaction)
        self._save_data()
    
    def update_balance(self, username, amount):
        """Update user's balance"""
        if username in self.data['users']:
            current = Decimal(str(self.data['users'][username].get('balance', 100000.0)))
            self.data['users'][username]['balance'] = float(current + Decimal(str(amount)))
            self._save_data()
    
    def get_balance(self, username):
        """Get user's balance"""
        if username in self.data['users']:
            return Decimal(str(self.data['users'][username].get('balance', 100000.0)))
        return Decimal('0')
    
    def send_notification(self, username, subject, message):
        """Local notification (just log it)"""
        print(f"[NOTIFICATION] {subject} - {message}")

# Create local storage instance
local_storage = LocalStorage()


# Admin credentials
ADMIN_USERNAME = 'admin'
ADMIN_PASSWORD = 'admin123'  # Change this in production!

# Stock database
STOCK_DATABASE = {
    'AAPL': {'name': 'Apple Inc.', 'price': 182.45, 'change': 2.35},
    'GOOGL': {'name': 'Alphabet Inc.', 'price': 140.82, 'change': -1.15},
    'MSFT': {'name': 'Microsoft Corp.', 'price': 380.61, 'change': 3.22},
    'AMZN': {'name': 'Amazon.com Inc.', 'price': 181.92, 'change': -0.88},
    'TSLA': {'name': 'Tesla Inc.', 'price': 238.45, 'change': 5.67},
    'META': {'name': 'Meta Platforms', 'price': 485.72, 'change': 8.34},
    'NFLX': {'name': 'Netflix Inc.', 'price': 247.18, 'change': -2.10},
    'NVIDIA': {'name': 'NVIDIA Corp.', 'price': 875.29, 'change': 12.45},
}

def convert_decimals(obj):
    """Recursively convert all Decimal objects to float/int"""
    if isinstance(obj, list):
        return [convert_decimals(item) for item in obj]
    elif isinstance(obj, dict):
        return {key: convert_decimals(val) for key, val in obj.items()}
    elif isinstance(obj, Decimal):
        # Convert to int if it's a whole number, else float
        if obj % 1 == 0:
            return int(obj)
        return float(obj)
    return obj

# Service abstraction - always use local storage on localhost
def get_service():
    """Get the local storage service"""
    return local_storage

def login_required(f):
    """Decorator for routes that require authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def is_admin(username):
    """Check if user is admin"""
    return username == ADMIN_USERNAME

def admin_required(f):
    """Decorator for admin-only routes"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'username' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        if session.get('username') != ADMIN_USERNAME:
            flash('Admin access required.', 'error')
            return redirect(url_for('dashboard'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/dashboard')
@login_required
def dashboard():
    try:
        username = session['username']
        service = get_service()
        user = service.get_user(username)
        portfolio = service.get_portfolio(username)
        transactions = convert_decimals(service.get_transactions(username))
        print(f"Dashboard - Portfolio for {username}: {portfolio}")

        # Calculate portfolio value
        portfolio_value = Decimal('0')
        portfolio_details = []
        for symbol, data in portfolio.items():
            try:
                if symbol in STOCK_DATABASE:
                    current_price = Decimal(str(STOCK_DATABASE[symbol]['price']))
                    quantity = int(data.get('quantity', 0))
                    avg_price = Decimal(str(data.get('avg_price', 0)))
                    
                    if quantity <= 0:
                        continue
                    
                    value = quantity * current_price
                    pnl = (current_price - avg_price) * quantity
                    portfolio_value += value
                    portfolio_details.append({
                        'symbol': symbol,
                        'name': STOCK_DATABASE[symbol]['name'],
                        'quantity': quantity,
                        'avg_price': float(avg_price),
                        'current_price': float(current_price),
                        'value': float(value),
                        'pnl': float(pnl)
                    })
            except Exception as symbol_error:
                print(f"Error processing symbol {symbol} in dashboard: {str(symbol_error)}")
                continue

        # Ensure balance is Decimal for calculation
        balance = user['balance'] if user and isinstance(user['balance'], Decimal) else Decimal(str(user['balance'] if user else 0))
        total_value = balance + portfolio_value

        return render_template('dashboard.html',
                             username=username,
                             user=user,
                             balance=float(balance),
                             portfolio=portfolio_details,
                             portfolio_value=float(portfolio_value),
                             total_value=float(total_value),
                             transactions=transactions[-10:],  # Last 10 transactions
                             stocks=STOCK_DATABASE)
    except Exception as e:
        print(f"Dashboard error: {str(e)}")
        import traceback
        traceback.print_exc()
        flash(f'Error loading dashboard: {str(e)}', 'error')
        return redirect(url_for('home'))

@app.route('/trade')
@login_required
def trade():
    return render_template('trade.html', stocks=STOCK_DATABASE)

@app.route('/api/buy', methods=['POST'])
@login_required
def buy_stock():
    try:
        username = session['username']
        data = request.get_json()
        symbol = data.get('symbol')
        quantity = int(data.get('quantity', 0))

        if not symbol or quantity <= 0:
            return jsonify({'success': False, 'error': 'Invalid data'})

        if symbol not in STOCK_DATABASE:
            return jsonify({'success': False, 'error': 'Stock not found'})

        service = get_service()
        user = service.get_user(username)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'})

        price = Decimal(str(STOCK_DATABASE[symbol]['price']))
        total_cost = price * quantity

        if user['balance'] < total_cost:
            return jsonify({'success': False, 'error': 'Insufficient balance'})

        # Update user balance
        new_balance = user['balance'] - total_cost
        service.update_balance(username, -total_cost)

        # Update portfolio
        portfolio = service.get_portfolio(username)
        if symbol in portfolio:
            current_qty = portfolio[symbol]['quantity']
            current_avg = portfolio[symbol]['avg_price']
            new_qty = current_qty + quantity
            new_avg = ((current_avg * current_qty) + (price * quantity)) / new_qty
            service.add_to_portfolio(username, symbol, quantity, price)
        else:
            service.add_to_portfolio(username, symbol, quantity, price)

        # Add transaction
        service.add_transaction(username, 'BUY', symbol, quantity, price)

        # Send notification
        service.send_notification(
            username,
            'Stock Purchase',
            f"Bought {quantity} shares of {symbol} at ${price:.2f} each. Total: ${total_cost:.2f}"
        )

        return jsonify({'success': True, 'message': f'Successfully bought {quantity} shares of {symbol}'})
    
    except Exception as e:
        print(f"Buy error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'Error: {str(e)}'})
    
    except Exception as e:
        print(f"Buy error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'Error: {str(e)}'})

@app.route('/api/sell', methods=['POST'])
@login_required
def sell_stock():
    try:
        username = session['username']
        data = request.get_json()
        symbol = data.get('symbol')
        quantity = int(data.get('quantity', 0))

        if not symbol or quantity <= 0:
            return jsonify({'success': False, 'error': 'Invalid data'})

        service = get_service()
        portfolio = service.get_portfolio(username)
        if symbol not in portfolio or portfolio[symbol]['quantity'] < quantity:
            return jsonify({'success': False, 'error': 'Insufficient shares'})

        price = Decimal(str(STOCK_DATABASE[symbol]['price']))
        total_value = price * quantity

        # Update portfolio
        current_qty = portfolio[symbol]['quantity']
        if current_qty == quantity:
            # Remove from portfolio
            service.remove_from_portfolio(username, symbol, quantity)
        else:
            service.remove_from_portfolio(username, symbol, quantity)

        # Update user balance
        user = service.get_user(username)
        new_balance = user['balance'] + total_value
        service.update_balance(username, total_value)

        # Add transaction
        service.add_transaction(username, 'SELL', symbol, quantity, price)

        # Send notification
        service.send_notification(
            username,
            'Stock Sale',
            f"Sold {quantity} shares of {symbol} at ${price:.2f} each. Total: ${total_value:.2f}"
        )

        return jsonify({'success': True, 'message': f'Successfully sold {quantity} shares of {symbol}'})
    
    except Exception as e:
        print(f"Sell error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'Error: {str(e)}'})
    
    except Exception as e:
        print(f"Sell error: {str(e)}")
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'Error: {str(e)}'})

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '').strip()

            if not username or not password:
                flash('Please fill in all fields', 'error')
                return render_template('login.html')

            # Check admin login
            if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
                session['username'] = username
                flash('Admin login successful!', 'success')
                return redirect(url_for('admin_dashboard'))

            # Check user login using appropriate service
            service = get_service()
            if service.authenticate_user(username, password):
                session['username'] = username
                flash('Login successful!', 'success')
                return redirect(url_for('dashboard'))
            
            flash('Invalid credentials', 'error')

        except Exception as e:
            print(f"Login error: {e}")
            flash('An error occurred during login', 'error')

    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '').strip()
            confirm_password = request.form.get('confirm_password', '').strip()
            email = request.form.get('email', '').strip() or f"{username}@stock-trading.local"

            if not all([username, password, confirm_password]):
                flash('Please fill in all fields', 'error')
                return render_template('signup.html')

            # Validate password confirmation
            if password != confirm_password:
                flash('Passwords do not match', 'error')
                return render_template('signup.html')

            service = get_service()
            if service.get_user(username):
                flash('Username already exists', 'error')
                print(f"Signup error: Username {username} already exists")
            else:
                print(f"Attempting to create user: {username}")
                if service.create_user(username, password, email):
                    print(f"User {username} created successfully")
                    service.send_notification(
                        username,
                        'Account Created',
                        f"Welcome to Stock Trading Platform! Your account has been created successfully."
                    )
                    flash('Account created successfully! Please login.', 'success')
                    return redirect(url_for('login'))
                else:
                    print(f"Failed to create user: {username}")
                    flash('Error creating account', 'error')

        except Exception as e:
            print(f"Signup exception: {str(e)}")
            import traceback
            traceback.print_exc()
            flash('An error occurred during signup', 'error')

    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('Logged out successfully', 'success')
    return redirect(url_for('home'))

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['username'] = username
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid admin credentials', 'error')

    return render_template('admin_login.html')

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    # Get all users
    try:
        users = [local_storage.get_user(username) or {'username': username} for username in local_storage.data['users'].keys()]
        users = [u for u in users if u.get('username')]
    except Exception as e:
        print(f"Error scanning users: {str(e)}")
        import traceback
        traceback.print_exc()
        users = []

    # Get all transactions
    try:
        all_transactions = []
        for username in local_storage.data['transactions'].keys():
            user_txs = local_storage.get_transactions(username)
            all_transactions.extend(user_txs)
        transactions = sorted(all_transactions, key=lambda x: x.get('timestamp', ''), reverse=True)
    except Exception as e:
        print(f"Error scanning transactions: {str(e)}")
        import traceback
        traceback.print_exc()
        transactions = []

    # Calculate stats
    total_users = len(users)
    total_balance = sum(float(user.get('balance', 0)) for user in users)
    total_transactions = len(transactions)

    # Enrich user data with portfolio and transaction info
    enriched_users = []
    service = get_service()
    for user in users:
        username = user.get('username', '')
        try:
            portfolio = service.get_portfolio(username)
            portfolio_value = Decimal('0')
            for symbol, data in portfolio.items():
                if symbol in STOCK_DATABASE:
                    current_price = Decimal(str(STOCK_DATABASE[symbol]['price']))
                    quantity = int(data.get('quantity', 0))
                    portfolio_value += quantity * current_price
            
            user_transactions = [t for t in transactions if t.get('username') == username]
            
            enriched_users.append({
                'username': username,
                'balance': user.get('balance', 0),
                'portfolio_value': float(portfolio_value),
                'total_value': user.get('balance', 0) + float(portfolio_value),
                'transactions_count': len(user_transactions),
                'created_at': user.get('created_at', 'N/A')
            })
        except Exception as e:
            print(f"Error enriching user {username}: {str(e)}")
            enriched_users.append({
                'username': username,
                'balance': user.get('balance', 0),
                'portfolio_value': 0,
                'total_value': user.get('balance', 0),
                'transactions_count': 0,
                'created_at': user.get('created_at', 'N/A')
            })

    return render_template('admin_dashboard.html',
                         users=enriched_users,
                         total_users=total_users,
                         total_balance=float(total_balance),
                         total_transactions=total_transactions,
                         transactions=transactions[:50])

@app.route('/admin/user/<username>')
@admin_required
def admin_view_user(username):
    try:
        service = get_service()
        user = convert_decimals(service.get_user(username))
        if not user:
            flash('User not found', 'error')
            return redirect(url_for('admin_dashboard'))

        portfolio = service.get_portfolio(username)
        all_transactions = service.get_transactions(username)
        transactions = convert_decimals(all_transactions)
        print(f"Admin - Portfolio for {username}: {portfolio}")

        # Calculate portfolio details and value
        portfolio_details = []
        portfolio_value = Decimal('0')
        for symbol, data in portfolio.items():
            try:
                if symbol in STOCK_DATABASE:
                    current_price = Decimal(str(STOCK_DATABASE[symbol]['price']))
                    quantity = int(data.get('quantity', 0))
                    avg_price = Decimal(str(data.get('avg_price', 0)))
                    
                    if quantity <= 0:
                        continue
                    
                    value = quantity * current_price
                    portfolio_value += value
                    gain_loss = (current_price - avg_price) * quantity
                    portfolio_details.append({
                        'symbol': symbol,
                        'name': STOCK_DATABASE[symbol]['name'],
                        'shares': quantity,
                        'avg_price': float(avg_price),
                        'current_price': float(current_price),
                        'position_value': float(value),
                        'gain_loss': float(gain_loss)
                    })
            except Exception as symbol_error:
                print(f"Error processing symbol {symbol} in admin: {str(symbol_error)}")
                continue

        balance = float(user.get('balance', 0))
        total_value = balance + float(portfolio_value)

        return render_template('admin_user_detail.html',
                             username=username,
                             user_data=user,
                             user=user,
                             balance=balance,
                             portfolio=portfolio_details,
                             portfolio_value=float(portfolio_value),
                             total_value=total_value,
                             transactions=transactions)
    except Exception as e:
        print(f"Admin user detail error: {str(e)}")
        import traceback
        traceback.print_exc()
        flash(f'Error loading user details: {str(e)}', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/delete-user/<username>', methods=['POST'])
@admin_required
def delete_user(username):
    try:
        if username == ADMIN_USERNAME:
            return jsonify({'success': False, 'error': 'Cannot delete admin user'})
        
        service = get_service()
        
        # Delete user from local storage
        if username in local_storage.data['users']:
            del local_storage.data['users'][username]
        if username in local_storage.data['portfolios']:
            del local_storage.data['portfolios'][username]
        if username in local_storage.data['transactions']:
            del local_storage.data['transactions'][username]
        local_storage._save_data()
        
        print(f"User {username} deleted successfully")
        return jsonify({'success': True, 'message': f'User {username} deleted'})
    
    except Exception as e:
        print(f"Delete user error: {str(e)}")
        return jsonify({'success': False, 'error': str(e)})



@app.route('/portfolio')
@login_required
def portfolio():
    try:
        username = session['username']
        service = get_service()
        portfolio = service.get_portfolio(username)
        print(f"Portfolio data for {username}: {portfolio}")

        portfolio_details = []
        for symbol, data in portfolio.items():
            try:
                print(f"Processing symbol {symbol}: {data}")
                if symbol in STOCK_DATABASE:
                    current_price = Decimal(str(STOCK_DATABASE[symbol]['price']))
                    quantity = int(data.get('quantity', 0))
                    avg_price = Decimal(str(data.get('avg_price', 0)))
                    
                    if quantity <= 0:
                        continue
                    
                    position_value = quantity * current_price
                    gain_loss = (current_price - avg_price) * quantity
                    gain_loss_percent = ((current_price - avg_price) / avg_price * 100) if avg_price > 0 else 0
                    
                    portfolio_details.append({
                        'symbol': symbol,
                        'name': STOCK_DATABASE[symbol]['name'],
                        'shares': quantity,
                        'avg_price': float(avg_price),
                        'current_price': float(current_price),
                        'position_value': float(position_value),
                        'gain_loss': float(gain_loss),
                        'gain_loss_percent': float(gain_loss_percent)
                    })
                    print(f"✓ Added {symbol} to portfolio_details")
            except Exception as symbol_error:
                print(f"Error processing symbol {symbol}: {str(symbol_error)}")
                import traceback
                traceback.print_exc()
                continue

        print(f"Final portfolio_details: {portfolio_details}")
        return render_template('portfolio.html', portfolio=portfolio_details)
    except Exception as e:
        print(f"Portfolio error: {str(e)}")
        import traceback
        traceback.print_exc()
        flash(f'Error loading portfolio: {str(e)}', 'error')
        return redirect(url_for('dashboard'))

@app.route('/transactions')
@login_required
def transactions():
    username = session['username']
    service = get_service()
    transactions = service.get_transactions(username)
    return render_template('transactions.html', transactions=transactions)

@app.route('/about')
def about():
    return render_template('about.html')

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=True)