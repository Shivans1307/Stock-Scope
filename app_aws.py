import sys
import os
import subprocess


# Quick bootstrap: if Flask isn't installed in the current interpreter,
# try to install requirements (or Flask) and re-exec this script so
# the user can run `python app_aws.py` directly without manual setup.
def _ensure_flask_installed():
    try:
        import flask  # noqa: F401
        return
    except ModuleNotFoundError:
        print('\n[bootstrap] Flask not found in this Python environment.')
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
            sys.exit(1)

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

# ============================================================================
# AWS SERVICE LAYER - DynamoDB & SNS Integration
# ============================================================================

import boto3
from botocore.exceptions import ClientError
from boto3.dynamodb.conditions import Key

class AWSService:
    """AWS DynamoDB and SNS service layer for Stock Trading Platform"""
    
    def __init__(self):
        # AWS Configuration
        self.region = 'us-east-1'
        self.topic_arn = os.environ.get(
            'SNS_TOPIC_ARN',
            'arn:aws:sns:us-east-1:YOUR_ACCOUNT_ID:stock-trading-notifications'
        )

        # Initialize AWS services
        try:
            self.dynamodb = boto3.resource('dynamodb', region_name=self.region)
            self.sns = boto3.client('sns', region_name=self.region)

            # Connect to DynamoDB tables
            self.users_table = self.dynamodb.Table('StockTradingUsers')
            self.portfolios_table = self.dynamodb.Table('StockTradingPortfolios')
            self.transactions_table = self.dynamodb.Table('StockTradingTransactions')
            self.admin_settings_table = self.dynamodb.Table('StockTradingAdminSettings')

            # Test table connectivity
            self.users_table.table_status

            print("✓ AWS services initialized successfully")

        except Exception as e:
            print(f"✗ AWS initialization failed: {e}")
            raise

    def send_notification(self, username, subject, message):
        """Send SNS email notification"""
        try:
            if 'YOUR_ACCOUNT_ID' in self.topic_arn:
                print(f"⚠ SNS topic ARN not configured; skipping notification: {subject}")
                return

            full_message = (
                f"User: {username}\n"
                f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                f"\n{message}"
            )
            self.sns.publish(
                TopicArn=self.topic_arn,
                Subject=f"[Stock Trading] {subject}",
                Message=full_message
            )
            print(f"✓ Notification sent: {subject}")
        except ClientError as e:
            print(f"✗ SNS error: {e}")
        except Exception as e:
            print(f"✗ Notification failed: {e}")

    def get_user(self, username):
        """Get user from DynamoDB"""
        try:
            response = self.users_table.get_item(Key={'username': username})
            user = response.get('Item')
            if user:
                # Ensure balance is Decimal for consistency
                user['balance'] = Decimal(str(user.get('balance', '0')))
            return user
        except Exception as e:
            print(f"✗ Error getting user {username}: {e}")
            return None

    def authenticate_user(self, username, password):
        """Authenticate user by username and password"""
        try:
            user = self.get_user(username)
            if user and user.get('password') == password:
                return True
            return False
        except Exception as e:
            print(f"✗ Error authenticating user {username}: {e}")
            return False

    def update_balance(self, username, amount):
        """Update user balance by adding/subtracting an amount"""
        try:
            user = self.get_user(username)
            if not user:
                print(f"✗ User {username} not found")
                return False
            current_balance = Decimal(str(user.get('balance', 0)))
            new_balance = current_balance + Decimal(str(amount))
            self.users_table.update_item(
                Key={'username': username},
                UpdateExpression='SET balance = :val',
                ExpressionAttributeValues={':val': new_balance}
            )
            print(f"✓ Balance updated for {username}: {current_balance} → {new_balance}")
            return True
        except Exception as e:
            print(f"✗ Error updating balance for {username}: {e}")
            return False

    def create_user(self, username, password, email=None):
        """Create new user in DynamoDB"""
        try:
            print(f"Creating user: {username}")
            self.users_table.put_item(Item={
                'username': username,
                'password': password,
                'email': email or f"{username}@stock-trading.local",
                'created_at': datetime.now().isoformat(),
                'balance': Decimal('100000.00')
            })
            print(f"✓ User created successfully: {username}")
            return True
        except Exception as e:
            print(f"✗ Error creating user {username}: {str(e)}")
            import traceback
            traceback.print_exc()
            return False

    def get_portfolio(self, username):
        """Get user portfolio from DynamoDB"""
        try:
            response = self.portfolios_table.query(
                KeyConditionExpression=Key('username').eq(username)
            )
            portfolio = {}
            for item in response.get('Items', []):
                portfolio[item['symbol']] = {
                    'quantity': int(item['quantity']),
                    'avg_price': Decimal(str(item['avg_price']))
                }
            return portfolio
        except Exception as e:
            print(f"✗ Error getting portfolio for {username}: {e}")
            return {}

    def update_portfolio(self, username, symbol, quantity, price):
        """Update user portfolio in DynamoDB"""
        try:
            self.portfolios_table.put_item(Item={
                'username': username,
                'symbol': symbol,
                'quantity': int(quantity),
                'avg_price': Decimal(str(price))
            })
            print(f"✓ Portfolio updated: {username} | {symbol} | qty={quantity} | price={price}")
            return True
        except Exception as e:
            print(f"✗ Error updating portfolio for {username}: {e}")
            return False

    def remove_from_portfolio(self, username, symbol, quantity=None):
        """Remove or reduce stock holdings in portfolio"""
        try:
            if quantity is None:
                # Remove entire symbol
                self.portfolios_table.delete_item(Key={'username': username, 'symbol': symbol})
                print(f"✓ Removed {symbol} from portfolio for {username}")
            else:
                # Reduce quantity
                portfolio = self.get_portfolio(username)
                if symbol in portfolio:
                    current_qty = portfolio[symbol]['quantity']
                    new_qty = current_qty - int(quantity)
                    if new_qty <= 0:
                        self.portfolios_table.delete_item(Key={'username': username, 'symbol': symbol})
                        print(f"✓ Removed {symbol} from portfolio (qty exhausted)")
                    else:
                        self.update_portfolio(username, symbol, new_qty, portfolio[symbol]['avg_price'])
            return True
        except Exception as e:
            print(f"✗ Error removing from portfolio for {username}: {e}")
            return False

    def add_transaction(self, username, transaction_type, symbol, quantity, price):
        """Add transaction to DynamoDB"""
        try:
            transaction_id = f"{username}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{symbol}"
            self.transactions_table.put_item(Item={
                'username': username,
                'transaction_id': transaction_id,
                'type': transaction_type,
                'symbol': symbol,
                'quantity': int(quantity),
                'price': Decimal(str(price)),
                'total': Decimal(str(price)) * Decimal(str(quantity)),
                'timestamp': datetime.now().isoformat()
            })
            print(f"✓ Transaction added: {username} | {transaction_type} | {symbol}")
            return True
        except Exception as e:
            print(f"✗ Error adding transaction for {username}: {e}")
            return False

    def get_transactions(self, username):
        """Get user transactions from DynamoDB"""
        try:
            response = self.transactions_table.query(
                KeyConditionExpression=Key('username').eq(username)
            )
            transactions = response.get('Items', [])
            # Ensure proper typing for Decimal fields
            for tx in transactions:
                tx['quantity'] = int(tx.get('quantity', 0))
                tx['price'] = Decimal(str(tx.get('price', 0)))
                tx['total'] = Decimal(str(tx.get('total', 0)))
            return transactions
        except Exception as e:
            print(f"✗ Error getting transactions for {username}: {e}")
            return []

    def create_dynamodb_tables(self):
        """Create all required DynamoDB tables"""
        tables_config = {
            'StockTradingUsers': {
                'KeySchema': [{'AttributeName': 'username', 'KeyType': 'HASH'}],
                'AttributeDefinitions': [{'AttributeName': 'username', 'AttributeType': 'S'}],
            },
            'StockTradingPortfolios': {
                'KeySchema': [
                    {'AttributeName': 'username', 'KeyType': 'HASH'},
                    {'AttributeName': 'symbol', 'KeyType': 'RANGE'}
                ],
                'AttributeDefinitions': [
                    {'AttributeName': 'username', 'AttributeType': 'S'},
                    {'AttributeName': 'symbol', 'AttributeType': 'S'}
                ],
            },
            'StockTradingTransactions': {
                'KeySchema': [
                    {'AttributeName': 'username', 'KeyType': 'HASH'},
                    {'AttributeName': 'transaction_id', 'KeyType': 'RANGE'}
                ],
                'AttributeDefinitions': [
                    {'AttributeName': 'username', 'AttributeType': 'S'},
                    {'AttributeName': 'transaction_id', 'AttributeType': 'S'}
                ],
            },
            'StockTradingAdminSettings': {
                'KeySchema': [{'AttributeName': 'setting_key', 'KeyType': 'HASH'}],
                'AttributeDefinitions': [{'AttributeName': 'setting_key', 'AttributeType': 'S'}],
            }
        }

        print("\n" + "=" * 60)
        print("Creating DynamoDB Tables...")
        print("=" * 60)

        for table_name, config in tables_config.items():
            try:
                self.dynamodb.meta.client.describe_table(TableName=table_name)
                print(f"✓ Table {table_name} already exists (skipped)")
            except ClientError as e:
                if e.response['Error']['Code'] == 'ResourceNotFoundException':
                    print(f"📋 Creating table: {table_name}...")
                    try:
                        table = self.dynamodb.create_table(
                            TableName=table_name,
                            KeySchema=config['KeySchema'],
                            AttributeDefinitions=config['AttributeDefinitions'],
                            BillingMode='PAY_PER_REQUEST'
                        )
                        table.wait_until_exists()
                        print(f"  ✓ {table_name} created successfully")
                    except Exception as create_error:
                        print(f"  ✗ Error creating {table_name}: {create_error}")
                else:
                    print(f"✗ Error checking {table_name}: {e}")

        print("=" * 60 + "\n")

# Initialize AWS service
try:
    aws_service = AWSService()
    print("✓ AWS service initialized")
except Exception as e:
    print(f"✗ FATAL: AWS service failed to initialize: {e}")
    print("  This app requires AWS. Check DynamoDB tables and AWS credentials.")
    sys.exit(1)

# Dummy LocalStorage (not used - AWS only)
class LocalStorage:
    """Dummy local storage - not used in AWS mode"""
    pass

# Print startup message
print("\n" + "="*50)
print("Stock Trading Platform - AWS EC2 Mode")
print("="*50)
print("AWS Region: us-east-1")
print("Running on http://0.0.0.0:5000")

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
        if obj % 1 == 0:
            return int(obj)
        return float(obj)
    return obj

# Service abstraction - always use AWS
def get_service():
    """Get the AWS service"""
    return aws_service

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

        balance = user['balance'] if user and isinstance(user['balance'], Decimal) else Decimal(str(user['balance'] if user else 0))
        total_value = balance + portfolio_value

        return render_template('dashboard.html',
                             username=username,
                             user=user,
                             balance=float(balance),
                             portfolio=portfolio_details,
                             portfolio_value=float(portfolio_value),
                             total_value=float(total_value),
                             transactions=transactions[-10:],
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
        service.update_balance(username, -total_cost)

        # Update portfolio
        portfolio = service.get_portfolio(username)
        if symbol in portfolio:
            current_qty = portfolio[symbol]['quantity']
            current_avg = portfolio[symbol]['avg_price']
            new_qty = current_qty + quantity
            new_avg = ((current_avg * current_qty) + (price * quantity)) / new_qty
            service.update_portfolio(username, symbol, new_qty, new_avg)
        else:
            service.update_portfolio(username, symbol, quantity, price)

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
        service.remove_from_portfolio(username, symbol, quantity)

        # Update user balance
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

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '').strip()

            if not username or not password:
                flash('Please fill in all fields', 'error')
                return render_template('login.html')

            if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
                session['username'] = username
                flash('Admin login successful!', 'success')
                return redirect(url_for('admin_dashboard'))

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

            if password != confirm_password:
                flash('Passwords do not match', 'error')
                return render_template('signup.html')

            service = get_service()
            if service.get_user(username):
                flash('Username already exists', 'error')
            else:
                if service.create_user(username, password, email):
                    service.send_notification(
                        username,
                        'Account Created',
                        f"Welcome! Your account has been created successfully."
                    )
                    flash('Account created successfully! Please login.', 'success')
                    return redirect(url_for('login'))
                else:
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
    try:
        response = aws_service.users_table.scan()
        users = convert_decimals(response.get('Items', []))

        # Get all transactions
        try:
            response = aws_service.transactions_table.scan()
            transactions = convert_decimals(response.get('Items', []))
            transactions.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        except Exception as e:
            print(f"Error scanning transactions: {str(e)}")
            transactions = []

        total_users = len(users)
        total_balance = sum(float(user.get('balance', 0)) for user in users)
        total_transactions = len(transactions)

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
    except Exception as e:
        print(f"Admin dashboard error: {str(e)}")
        flash('Error loading admin dashboard', 'error')
        return redirect(url_for('home'))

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
        
        # Delete user data from DynamoDB
        aws_service.users_table.delete_item(Key={'username': username})
        portfolio = aws_service.get_portfolio(username)
        for symbol in portfolio.keys():
            aws_service.portfolios_table.delete_item(Key={'username': username, 'symbol': symbol})
        transactions = aws_service.get_transactions(username)
        for trans in transactions:
            aws_service.transactions_table.delete_item(
                Key={'username': username, 'transaction_id': trans.get('transaction_id')}
            )
        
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
    print("=" * 50)
    print("Stock Trading Platform - AWS EC2 Mode")
    print("=" * 50)
    print("AWS Region: us-east-1")
    print("SNS Topic: stock-trading-notifications")
    print("Running on http://0.0.0.0:5000")
    app.run(host='0.0.0.0', port=5000, debug=False)
