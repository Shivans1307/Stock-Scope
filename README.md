# 📈 Stock Trading Platform with AWS Deployment

A user-friendly web application for simulated stock trading with powerful admin management capabilities. Deployed on AWS with DynamoDB, SNS notifications, and EC2.

## 🎯 Features

### Core MVP Features
✅ **User Registration & Authentication**
- Create account with username and password
- Virtual currency allocation ($10,000 starting balance)
- Secure session management

✅ **AWS Integration**
- DynamoDB for data storage (users, portfolios, transactions)
- SNS email notifications for trades
- IAM role-based authentication
- Production-ready deployment

✅ **Landing & About Pages**
- Professional home page with features showcase
- Detailed about page explaining the platform
- Easy navigation to signup/login

✅ **Admin System**
- Separate admin login portal
- Comprehensive admin dashboard
- User management capabilities
- View detailed user information
- Platform statistics and analytics

✅ **Stock Search & Discovery**
- Search for stocks by symbol (AAPL, GOOGL, MSFT, etc.)
- Real-time stock price display
- Stock performance indicators (price change %)
- 8 pre-loaded popular stocks

✅ **Buy/Sell Orders**
- Execute buy orders (deduct from balance, add to portfolio)
- Execute sell orders (remove from portfolio, add to balance)
- Real-time order confirmation
- Quantity adjustment with +/- buttons
- Email notifications for all trades

✅ **Portfolio Management**
- View all holdings with detailed information
- Track average purchase price vs. current price
- Calculate gain/loss per position
- Calculate total portfolio value
- Visual profit/loss indicators

✅ **Transaction History**
- Complete buy/sell order history
- Sortable and filterable transactions
- Transaction details (symbol, quantity, price, total)
- Status tracking

## 🗂️ Project Structure

```
stock-trading-platform/
├── app.py                          # Flask backend with admin system
├── requirements.txt                # Python dependencies
├── templates/
│   ├── base.html                  # Base layout template
│   ├── home.html                  # Landing page (NEW!)
│   ├── about.html                 # About page (NEW!)
│   ├── login.html                 # User login page
│   ├── signup.html                # Registration page
│   ├── admin_login.html           # Admin login page (NEW!)
│   ├── admin_dashboard.html       # Admin dashboard (NEW!)
│   ├── admin_user_detail.html     # User detail view (NEW!)
│   ├── dashboard.html             # Main user dashboard
│   ├── trade.html                 # Trading interface
│   ├── portfolio.html             # Portfolio view
│   └── transactions.html          # Transaction history
├── static/
│   ├── style.css                  # Complete styling
│   └── script.js                  # Frontend JavaScript
├── trading_data.json              # User data storage (auto-created)
└── README.md                       # This file
```

## 🚀 Getting Started

### Prerequisites
- Python 3.8+
- pip (Python package manager)

### Installation

1. **Clone/Download the project**
```bash
cd stock-trading-platform
```

2. **Install dependencies**
```bash
pip install -r requirements.txt
```

3. **Run the application**
```bash
python app.py
```

4. **Access the application**
Open your browser and navigate to:
```
http://localhost:5000
```

## 👤 User Guide

### 1. Visit Home Page
- Navigate to `http://localhost:5000`
- View platform features and information
- Click "Get Started" or "Sign Up"

### 2. Create Account
- Enter username and password
- Confirm your password
- You'll receive $10,000 virtual currency to start trading

### 3. Login
- Enter your credentials on the login page
- You'll be redirected to the dashboard

### 4. Trade Stocks
- Navigate to the Trade section
- Search for a stock by symbol (e.g., AAPL)
- Adjust quantity and click Buy or Sell

### 5. Monitor Portfolio
- View all your holdings
- Track gains/losses in real-time
- See total portfolio value

## 🔐 Admin Guide

### Admin Access
**Default Admin Credentials:**
- Username: `admin`
- Password: `admin123`

**⚠️ IMPORTANT: Change these credentials in production!**

### Admin Login
1. Navigate to `http://localhost:5000/admin/login`
2. Enter admin credentials
3. Access admin dashboard

### Admin Capabilities

#### Dashboard Overview
- View total number of users
- Monitor total balance across all accounts
- Track total transactions
- See platform status

#### User Management
- **View All Users**: See complete list with details
  - Username
  - Account balance
  - Portfolio value
  - Total account value
  - Number of transactions
  - Account creation date

- **Search Users**: Quickly find specific users

- **View User Details**: Click "View" to see:
  - Complete account information
  - Portfolio holdings
  - Transaction history
  - Gains/losses

- **Delete Users**: Remove user accounts
  - Two-step confirmation required
  - Permanently deletes user and all data
  - Cannot be undone

### Admin Routes
- `/admin/login` - Admin login page
- `/admin/dashboard` - Main admin dashboard
- `/admin/user/<username>` - Detailed user view
- `/admin/delete-user/<username>` - Delete user (POST)

## 🔧 Configuration

### Change Admin Credentials (REQUIRED for Production)
In `app.py`, update:
```python
ADMIN_USERNAME = 'your-admin-username'
ADMIN_PASSWORD = 'your-secure-password'
```

### Change Secret Key (Production)
In `app.py`, replace:
```python
app.secret_key = 'your-secret-key-change-this-in-production'
```

With a strong random key:
```python
import secrets
app.secret_key = secrets.token_hex(32)
```

### Add More Stocks
In `app.py`, add to `STOCK_DATABASE`:
```python
'SYMBOL': {'name': 'Company Name', 'price': 123.45, 'change': 2.50}
```

## 📊 Available Stocks

Default stocks included in the platform:
- **AAPL** - Apple Inc.
- **GOOGL** - Alphabet Inc.
- **MSFT** - Microsoft Corp.
- **AMZN** - Amazon.com Inc.
- **TSLA** - Tesla Inc.
- **META** - Meta Platforms
- **NFLX** - Netflix Inc.
- **NVIDIA** - NVIDIA Corp.

## 🔒 Security Considerations

**⚠️ Important: This is a simulation/demo application**

For production deployment:
1. **Hash passwords** - Use werkzeug.security for password hashing
2. **Secure admin access** - Store admin credentials securely
3. **Use a database** - Replace JSON with PostgreSQL/MySQL
4. **Enable HTTPS** - Use SSL certificates
5. **CSRF Protection** - Implement CSRF tokens
6. **Input Validation** - Sanitize all user inputs
7. **Rate Limiting** - Prevent brute force attacks
8. **Session Security** - Use secure cookies
9. **Admin activity logging** - Track admin actions

## 📋 API Endpoints

### Public Routes
- `GET /` - Landing page
- `GET /about` - About page
- `GET /login` - User login page
- `POST /login` - User login
- `GET /signup` - Registration page
- `POST /signup` - Create account

### User Routes (Login Required)
- `GET /dashboard` - User dashboard
- `GET /trade` - Trading interface
- `GET /portfolio` - Portfolio view
- `GET /transactions` - Transaction history
- `GET /api/stocks` - Get all stocks
- `GET /api/stock/<symbol>` - Get stock details
- `POST /api/buy` - Execute buy order
- `POST /api/sell` - Execute sell order

### Admin Routes (Admin Access Required)
- `GET /admin/login` - Admin login page
- `POST /admin/login` - Admin authentication
- `GET /admin/dashboard` - Admin dashboard
- `GET /admin/user/<username>` - View user details
- `POST /admin/delete-user/<username>` - Delete user

### Common Routes
- `GET /logout` - Logout (user or admin)

## 🎨 Customization

### Change Color Scheme
Edit CSS variables in `static/style.css`:
```css
:root {
    --primary-color: #2563eb;
    --admin-color: #7c3aed;
    --success-color: #10b981;
    --danger-color: #ef4444;
}
```

### Modify Starting Balance
In `app.py`, change:
```python
'balance': 10000.00,  # Change this value
```

## 🛠 Troubleshooting

### Admin Cannot Login
- Verify credentials in `app.py`
- Check for typos in username/password
- Ensure you're at `/admin/login` not `/login`

### Users Not Showing in Admin
- Ensure users have been created via signup
- Check `trading_data.json` exists
- Verify file permissions

### Port Already in Use
```python
app.run(debug=True, port=5001)  # Change port
```

### Cannot Delete User
- Check admin is logged in
- Verify user exists in database
- Check console for errors

## 📚 New Features Summary

### 1. Landing Page (`/`)
- Professional hero section
- Feature showcase
- Platform statistics
- Call-to-action buttons

### 2. About Page (`/about`)
- Mission statement
- Detailed features list
- Technology stack
- Educational focus

### 3. Admin System
- Separate admin authentication
- User management dashboard
- Detailed user analytics
- User deletion capability
- Search functionality

## 🎓 Learning Objectives

This project now demonstrates:
- ✅ Full-stack web development
- ✅ Multi-role authentication (User + Admin)
- ✅ User management systems
- ✅ Admin dashboards and analytics
- ✅ CRUD operations
- ✅ RESTful API design
- ✅ Session management for multiple user types
- ✅ Data visualization and reporting
- ✅ Responsive web design

## 🚀 Quick Start Commands

### Local Development
```bash
# Install dependencies
pip install -r requirements.txt

# Run the application
python app.py

# Access as user
http://localhost:5000

# Access as admin
http://localhost:5000/admin/login
```

### AWS Production Deployment
Follow the `AWS_DEPLOYMENT_GUIDE.md` for complete AWS setup:

```bash
# On EC2 instance
git clone https://github.com/YOUR_USERNAME/stock-trading-platform.git
cd stock-trading-platform
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
nano aws.py  # Update SNS ARN
gunicorn --workers 4 --bind 0.0.0.0:5000 app:app
```

## 📞 Support

For issues with:
- **User features**: Check user guide section
- **Admin features**: Check admin guide section
- **AWS Deployment**: Check `AWS_DEPLOYMENT_GUIDE.md`
- **Technical issues**: Review troubleshooting section

---

**Happy Trading! 📊💰**

*Remember: This is a simulated trading platform for educational purposes. The admin system helps manage users in a learning environment.*