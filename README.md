# AWS Telegram Bot

A serverless Telegram bot on AWS that stores files in S3, manages user data in DynamoDB, and scans files/URLs with VirusTotal. Built with Terraform for infrastructure as code.

---

## Features

- **File Storage** - Upload photos, videos, and documents to S3 with presigned download links
- **Data Management** - Save, list, and delete text entries in DynamoDB
- **Security Scanning** - Scan files and URLs with VirusTotal API
- **Interactive UI** - Inline keyboards with buttons for easy file management
- **Structured Logging** - JSON logs with full request context and error tracking
- **Monitoring** - CloudWatch alarms for errors, throttles, and performance issues
- **Secure** - API keys in Secrets Manager, user data isolation

---

## Architecture

```
Telegram → API Gateway → Lambda → S3 / DynamoDB / Secrets Manager
                                 ↓
                          CloudWatch Logs + Alarms
                                 ↓
                           VirusTotal API
```

**AWS Services:**
- **Lambda** (Python 3.13) - Bot logic with structured JSON logging
- **API Gateway** - Webhook endpoint
- **DynamoDB** - User data storage
- **S3** - File storage with encryption
- **Secrets Manager** - Bot token & VirusTotal API key
- **CloudWatch** - Logs (14-day retention), metric filters, alarms

---

## Prerequisites

**Required:**
- [Terraform](https://www.terraform.io/downloads) ≥ 1.0
- [AWS CLI](https://aws.amazon.com/cli/) configured
- AWS account with `LabRole` (or equivalent IAM permissions)
- [Telegram Bot Token](https://t.me/BotFather) - Create a bot via BotFather
- [VirusTotal API Key](https://www.virustotal.com/gui/join-us) - Free tier (4 req/min)

---

## Quick Start

### 1. Configure Variables

Create `terraform.tfvars`:

```hcl
bot_token              = "YOUR_TELEGRAM_BOT_TOKEN"
virustotal_api_key     = "YOUR_VIRUSTOTAL_API_KEY"
s3_bucket_name         = "telegram-bot-files-storage-2025"
dynamodb_table_name    = "telegram-bot-user-data"
environment            = "aws-academy"
```

### 2. Install Python Dependencies

```bash
cd python
pip install -r requirements.txt -t . --upgrade
cd ..
```

### 3. Deploy Infrastructure

```bash
# Initialize Terraform
terraform init

# Preview changes
terraform plan

# Deploy (creates Lambda, API Gateway, S3, DynamoDB, Secrets, CloudWatch)
terraform apply --auto-approve
```

**Deployment time:** ~30-60 seconds

### 4. Test the Bot

Get the webhook URL from Terraform outputs:

```bash
terraform output webhook_url
```

The webhook is automatically configured during deployment. Send `/start` to your bot on Telegram to test!

### 5. Optional: Register Bot Commands

To make the commands appear in the Telegram menu (type `/` to see them), run the registration script once:

```bash
python set_commands.py
```

*Note: This is optional. You only need to run this if you want to update the command menu or set it up for the first time.*

---

## Bot Commands

Type `/` in Telegram to see the command menu:

**Getting Started:**
- `/start` - Welcome message with interactive menu
- `/help` - Show all commands
- `/menu` - Display main menu

**File Management:**
- Send any file → Automatically uploaded to S3
- `/files` - List your files with download/scan/delete buttons
- `/getfile <number>` - Get download link (1-hour expiry)

**Data Management:**
- `/save <text>` - Save text to DynamoDB
- `/list` - View all saved entries
- `/delete <number>` - Delete an entry

**Security Scanning:**
- `/scan <number>` - Scan file with VirusTotal
- `/scanurl <url>` - Scan URL for threats

---

## Monitoring & Logging

### Structured Logging

All Lambda functions use structured JSON logging:

**Log Format:**
- Consistent fields: `timestamp`, `level`, `message`, `aws_request_id`, `function_name`
- Request context: `user_id`, `chat_id`, `username`, `update_id`, `message_id`
- Action tracking: `command`, `action`, `outcome`, `duration_ms`
- Errors include: `error_type`, `error_message`, `stack_trace`

**Retention Policy:**
- Main Lambda: 14 days
- Webhook setter: 7 days
- Log groups managed via Terraform

**Metric Filter & Alarms:**
- Pattern: `{ $.level = "ERROR" }` captures all errors
- Alarm triggers on ≥1 error in 5 minutes
- Additional alarms: throttles (>0), high duration (>50s)
- Namespace: `TelegramBot/Lambda`

**Viewing Logs & Alarms:**
```bash
# JSON logs (real-time)
aws logs tail /aws/lambda/telegrambotfunction --follow --format json

# Filter errors only
aws logs tail /aws/lambda/telegrambotfunction --filter-pattern '{ $.level = "ERROR" }'

# Check alarm state
aws cloudwatch describe-alarms

# CloudWatch Insights queries
# Navigate to CloudWatch Console → Log group → Insights tab
```

**Alarm auto-reset:** Alarms return to OK automatically when next 5-minute window has 0 errors.

---

## Useful Commands

**View Terraform outputs:**
```bash
terraform output
terraform output webhook_url
```

**Check Lambda logs:**
```bash
aws logs tail /aws/lambda/telegrambotfunction --since 1h
```

**List S3 files:**
```bash
aws s3 ls s3://YOUR_BUCKET_NAME --recursive
```

**Scan DynamoDB table:**
```bash
aws dynamodb scan --table-name telegram-bot-user-data --select COUNT
```

**Verify webhook:**
```bash
curl "https://api.telegram.org/bot<YOUR_TOKEN>/getWebhookInfo"
```

---

## Security

- Secrets encrypted in Secrets Manager
- S3 files encrypted at rest
- User data isolated by user_id
- HTTPS only (API Gateway + Telegram)
- No hardcoded credentials
- Structured error logging with stack traces
- CloudWatch alarms for proactive monitoring

---

## Project Structure

```
.
├── main.tf                      # Root module
├── variables.tf                 # Input variables
├── outputs.tf                   # Outputs (webhook URL, ARNs)
├── terraform.tfvars             # Your secrets (gitignored)
│
├── python/                      # Lambda source code
│   ├── index.py                 # Bot logic (27 functions)
│   ├── logger_config.py         # Structured JSON logging
│   ├── context.py               # Request context manager
│   └── requirements.txt         # Dependencies
│
├── webhook_setter/              # Webhook automation Lambda
│   ├── index.py
│   └── requirements.txt
│
└── modules/                     # Terraform modules
    ├── lambda/                  # Main Lambda function
    ├── api_gateway/             # API Gateway HTTP API
    ├── dynamodb/                # DynamoDB table
    ├── s3/                      # S3 bucket
    ├── secrets/                 # Secrets Manager
    ├── monitoring/              # CloudWatch logs/alarms
    └── webhook_setter/          # Webhook automation
```

---

## License

MIT License
