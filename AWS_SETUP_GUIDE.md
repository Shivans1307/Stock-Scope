# AWS EC2 Deployment Guide - app_aws.py

## Overview
`app_aws.py` is configured to run on AWS EC2 instances with:
- **DynamoDB** for data storage (users, portfolios, transactions, admin settings)
- **SNS** for email notifications
- **IAM Role** for secure AWS credential management (no hardcoded keys)

---

## Prerequisites

### 1. EC2 Instance Setup
- **OS**: Amazon Linux 2 or Ubuntu 20.04+
- **Python**: 3.8+
- **Security Group**: Allow inbound on ports 80 (HTTP), 443 (HTTPS), 5000 (Flask dev)

### 2. IAM Role for EC2
Attach the following policy to your EC2 instance's IAM role:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "dynamodb:Query",
        "dynamodb:Scan",
        "dynamodb:CreateTable",
        "dynamodb:DescribeTable"
      ],
      "Resource": "arn:aws:dynamodb:us-east-1:*:table/StockTrading*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "sns:Publish"
      ],
      "Resource": "arn:aws:sns:us-east-1:*:stock-trading-*"
    }
  ]
}
```

---

## DynamoDB Tables

The app automatically creates these tables on startup (if they don't exist):

### 1. **StockTradingUsers**
- **Primary Key**: `username` (String)
- **Attributes**: password, email, balance, created_at

### 2. **StockTradingPortfolios**
- **Primary Key**: `username` (Hash) + `symbol` (Range)
- **Attributes**: quantity, avg_price

### 3. **StockTradingTransactions**
- **Primary Key**: `username` (Hash) + `transaction_id` (Range)
- **Attributes**: type (BUY/SELL), symbol, quantity, price, total, timestamp

### 4. **StockTradingAdminSettings**
- **Primary Key**: `setting_key` (String)
- **Attributes**: setting_value, updated_at

---

## SNS Configuration

### 1. Create SNS Topic
```bash
aws sns create-topic --name stock-trading-notifications --region us-east-1
```

### 2. Subscribe to Notifications
```bash
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:YOUR_ACCOUNT_ID:stock-trading-notifications \
  --protocol email \
  --notification-endpoint your-email@example.com
```

### 3. Environment Variable
Set the SNS topic ARN in your EC2 instance:
```bash
export SNS_TOPIC_ARN=arn:aws:sns:us-east-1:YOUR_ACCOUNT_ID:stock-trading-notifications
```

---

## Installation on EC2

### 1. Clone/Upload the Project
```bash
cd /home/ec2-user/
git clone <your-repo-url> stock-trading-platform
cd stock-trading-platform/stock-trading-platform/
```

### 2. Install Dependencies
```bash
python3 -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Set Environment Variables
```bash
export FLASK_SECRET_KEY=$(python3 -c 'import os; print(os.urandom(24).hex())')
export SNS_TOPIC_ARN=arn:aws:sns:us-east-1:YOUR_ACCOUNT_ID:stock-trading-notifications
```

### 4. Run the Application
```bash
python3 app_aws.py
```

The app will:
- Automatically initialize AWS services (DynamoDB, SNS)
- Create DynamoDB tables if they don't exist
- Start Flask server on `0.0.0.0:5000`

---

## Production Deployment

### Using Gunicorn with Systemd

1. **Create systemd service file** (`/etc/systemd/system/stock-trading.service`):
```ini
[Unit]
Description=Stock Trading Platform
After=network.target

[Service]
User=ec2-user
WorkingDirectory=/home/ec2-user/stock-trading-platform/stock-trading-platform
ExecStart=/usr/local/bin/gunicorn --workers 4 --bind 0.0.0.0:5000 app_aws:app
Restart=always
RestartSec=10
Environment="FLASK_SECRET_KEY=your-secret-key"
Environment="SNS_TOPIC_ARN=arn:aws:sns:us-east-1:YOUR_ACCOUNT_ID:stock-trading-notifications"

[Install]
WantedBy=multi-user.target
```

2. **Enable and start the service**:
```bash
sudo systemctl daemon-reload
sudo systemctl enable stock-trading
sudo systemctl start stock-trading
```

3. **Monitor the service**:
```bash
sudo systemctl status stock-trading
sudo journalctl -u stock-trading -f
```

---

## Using Nginx as Reverse Proxy

```nginx
server {
    listen 80;
    server_name your-domain.com;

    location / {
        proxy_pass http://127.0.0.1:5000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

---

## Key Improvements in app_aws.py

✅ **Fixed Issues**:
1. Fixed syntax error in `admin_dashboard()` (dangling else clause)
2. Proper use of `update_balance()` method instead of direct table updates
3. Consistent error handling across all routes
4. Added debug logging for portfolio operations
5. Proper authentication using `authenticate_user()` method
6. Initial balance of $100,000 for new users (matching app.py)

✅ **AWS Features**:
- **IAM Role-based authentication** (no hardcoded credentials)
- **DynamoDB** for scalable data storage
- **SNS** for email notifications on trades and account events
- **Automatic table creation** on first run
- **ProxyFix** for AWS Load Balancer compatibility

---

## Troubleshooting

### DynamoDB Table Issues
```bash
# Check if tables exist
aws dynamodb list-tables --region us-east-1

# Check table details
aws dynamodb describe-table --table-name StockTradingUsers --region us-east-1
```

### SNS Issues
```bash
# Check topic exists
aws sns list-topics --region us-east-1

# Test publishing
aws sns publish --topic-arn arn:aws:sns:us-east-1:YOUR_ACCOUNT_ID:stock-trading-notifications \
  --subject "Test" --message "Test message"
```

### IAM Permissions
```bash
# Check current identity
aws sts get-caller-identity

# Verify IAM role attached to EC2
aws ec2 describe-instances --instance-ids i-xxxxx --query 'Reservations[0].Instances[0].IamInstanceProfile'
```

---

## Security Best Practices

1. ✅ Use IAM roles instead of hardcoded credentials
2. ✅ Enable CloudWatch logs for monitoring
3. ✅ Use HTTPS/TLS with AWS Certificate Manager
4. ✅ Restrict security group inbound rules
5. ✅ Store sensitive data in AWS Secrets Manager
6. ✅ Enable DynamoDB encryption at rest
7. ✅ Use strong Flask secret key (auto-generated in setup)
8. ✅ Enable CloudTrail for audit logging

---

## Support & Logs

- **Flask logs**: Check stdout/stderr in systemd journal
- **DynamoDB metrics**: CloudWatch console
- **SNS delivery**: SNS console → Topic → Delivery status
- **EC2 logs**: `/var/log/messages` or `journalctl`
