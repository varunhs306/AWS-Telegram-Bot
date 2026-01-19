# AWS Telegram Bot

A serverless Telegram bot deployed on AWS using Terraform. The bot allows users to store text data in DynamoDB, upload files to S3, and scan files for viruses using VirusTotal API. All API keys are securely stored in AWS Secrets Manager.

## Features

✅ **Text Data Management** - Save, list, and delete text entries in DynamoDB  
✅ **File Storage** - Upload photos, videos, and documents to S3  
✅ **File Scanning** - Virus and URL scanning with VirusTotal API integration  
✅ **Interactive UI** - Inline keyboards with buttons for easy navigation  
✅ **Command Menu** - Type `/` in Telegram to see all available commands  
✅ **Secure Secrets** - API keys stored in AWS Secrets Manager  
✅ **Modular Design** - Reusable Terraform modules  
✅ **User Isolation** - Each user's data is private and isolated

---

## Architecture

```
Telegram Bot → API Gateway → Lambda Function
                                 ↓
                    ┌────────────┼────────────┐
                    ↓            ↓            ↓
                DynamoDB        S3      Secrets Manager
                (Text Data)  (Files)    (API Keys)
```

### AWS Services Used

- **Lambda** - Serverless compute for bot logic (Python 3.13)
- **API Gateway** - Webhook endpoint for Telegram
- **DynamoDB** - NoSQL database for user text data
- **S3** - Object storage for user files
- **Secrets Manager** - Secure storage for API keys
- **IAM** - Uses pre-existing LabRole for permissions

---

## Module Structure

```
.
├── main.tf                    # Root module - orchestrates all resources
├── variables.tf               # Root variables
├── outputs.tf                 # Root outputs
├── locals.tf                  # Local variables and common tags
├── provider.tf                # AWS provider configuration
├── terraform.tfvars           # Variable values (gitignored)
├── terraform.tfvars.example   # Example variable values
│
├── modules/
│   ├── lambda/                # Lambda function module
│   │   ├── main.tf           # Lambda function, packaging
│   │   ├── variables.tf      # Function name, runtime, timeout, etc.
│   │   └── outputs.tf        # Function ARN, name, invoke ARN
│   │
│   ├── api_gateway/           # API Gateway module
│   │   ├── main.tf           # REST API, resources, methods, deployment
│   │   ├── variables.tf      # API name, stage, Lambda integration
│   │   └── outputs.tf        # Webhook URL, API ID
│   │
│   ├── dynamodb/              # DynamoDB table module
│   │   ├── main.tf           # Table with keys, billing mode
│   │   ├── variables.tf      # Table name, keys, billing mode
│   │   └── outputs.tf        # Table name, ARN
│   │
│   ├── s3/                    # S3 bucket module
│   │   ├── main.tf           # Bucket with versioning, encryption
│   │   ├── variables.tf      # Bucket name, force destroy
│   │   └── outputs.tf        # Bucket name, ARN
│   │
│   └── secrets/               # Secrets Manager module
│       ├── main.tf           # Secrets for bot token and VirusTotal key
│       ├── variables.tf      # Secret values, environment, tags
│       └── outputs.tf        # Secret ARNs and names
│
└── python/                    # Lambda function source code
    ├── index.py              # Main handler - bot logic
    ├── requirements.txt      # Python dependencies (boto3, requests)
    └── [dependencies]        # Packaged dependencies

```

---

## Prerequisites

### Required Tools

- **[Terraform](https://www.terraform.io/downloads)** ≥ 1.0
- **[AWS CLI](https://aws.amazon.com/cli/)** configured with credentials
- **Python 3.13** (for local testing)
- **Git** (for version control)

### AWS Account Requirements

- **IAM Role**: Pre-existing `LabRole` with permissions for:
  - Lambda (create/update functions)
  - API Gateway (create REST APIs)
  - DynamoDB (create tables, read/write items)
  - S3 (create buckets, read/write objects)
  - Secrets Manager (create secrets, read values)
  - KMS (decrypt secrets)
  - CloudWatch Logs (create log groups/streams)

> **Note**: This project is designed for AWS Academy environments using the `LabRole`. For production AWS accounts, you'll need to create an IAM role with appropriate permissions (see [IAM_REQUIREMENTS.md](IAM_REQUIREMENTS.md)).

### API Keys

1. **Telegram Bot Token**
   - Create a bot via [BotFather](https://t.me/BotFather) on Telegram
   - Save the token (format: `1234567890:ABCdefGHIjklMNOpqrsTUVwxyz`)

2. **VirusTotal API Key**
   - Sign up at [VirusTotal](https://www.virustotal.com/gui/join-us)
   - Get your free API key from the API Key section
   - Free tier: 4 requests/minute, 500 requests/day

---

## Remote State Setup (Optional)

For team collaboration or CI/CD, configure remote state storage:

### S3 Backend Configuration

1. **Create S3 bucket for state:**
   ```bash
   aws s3 mb s3://your-terraform-state-bucket --region us-east-1
   ```

2. **Enable versioning:**
   ```bash
   aws s3api put-bucket-versioning \
     --bucket your-terraform-state-bucket \
     --versioning-configuration Status=Enabled
   ```

3. **Create DynamoDB table for state locking:**
   ```bash
   aws dynamodb create-table \
     --table-name terraform-state-lock \
     --attribute-definitions AttributeName=LockID,AttributeType=S \
     --key-schema AttributeName=LockID,KeyType=HASH \
     --billing-mode PAY_PER_REQUEST \
     --region us-east-1
   ```

4. **Update `provider.tf`:**
   ```hcl
   terraform {
     backend "s3" {
       bucket         = "your-terraform-state-bucket"
       key            = "telegram-bot/terraform.tfstate"
       region         = "us-east-1"
       dynamodb_table = "terraform-state-lock"
       encrypt        = true
     }
   }
   ```

5. **Migrate existing state:**
   ```bash
   terraform init -migrate-state
   ```

### Benefits of Remote State

- ✅ Team collaboration - shared state
- ✅ State locking - prevents concurrent modifications
- ✅ State versioning - rollback capability
- ✅ Encryption at rest
- ✅ Backup and disaster recovery

---

## Configuration

### 1. Clone the Repository

```bash
git clone <repository-url>
cd AWS-Telegram-Bot
```

### 2. Configure Variables

Copy the example file and edit with your values:

```bash
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars`:

```hcl
# Telegram Bot Configuration
bot_token = "1234567890:ABCdefGHIjklMNOpqrsTUVwxyz"

# VirusTotal API Key
virustotal_api_key = "your-virustotal-api-key-here"

# S3 Bucket for File Storage
s3_bucket_name = "telegram-bot-files-storage-2025"

# DynamoDB Table for User Data
dynamodb_table_name = "telegram-bot-user-data"

# Environment Name (optional)
environment = "aws-academy"
```

### Variables Reference

| Variable | Description | Type | Required | Sensitive | Default |
|----------|-------------|------|----------|-----------|---------|
| `bot_token` | Telegram Bot API Token | `string` | Yes | Yes | - |
| `virustotal_api_key` | VirusTotal API Key for file scanning | `string` | Yes | Yes | - |
| `s3_bucket_name` | S3 bucket name for file storage | `string` | Yes | No | - |
| `dynamodb_table_name` | DynamoDB table name for user data | `string` | Yes | No | - |
| `environment` | Environment name (dev/staging/prod) | `string` | No | No | `aws-academy` |

> **Security**: Never commit `terraform.tfvars` to version control. It's included in `.gitignore`.

---

## Deployment

### Step 1: Initialize Terraform

Download provider plugins and initialize modules:

```bash
terraform init
```

**Expected output:**
```
Initializing modules...
- api_gateway in modules/api_gateway
- dynamodb in modules/dynamodb
- lambda in modules/lambda
- s3 in modules/s3
- secrets in modules/secrets

Initializing the backend...
Initializing provider plugins...
Terraform has been successfully initialized!
```

### Step 2: Validate Configuration

Check for syntax errors:

```bash
terraform validate
```

### Step 3: Plan Deployment

Preview changes before applying:

```bash
terraform plan
```

**Review the plan** - you should see:
- 2 Secrets Manager secrets (bot token, VirusTotal key)
- 1 S3 bucket
- 1 DynamoDB table
- 1 Lambda function
- 1 API Gateway REST API with webhook endpoint

### Step 4: Deploy Infrastructure

Apply the changes:

```bash
terraform apply
```

Or skip the confirmation prompt:

```bash
terraform apply --auto-approve
```

**Deployment time**: ~30-60 seconds

### Step 5: Configure Telegram Webhook

After successful deployment, get the webhook URL:

```bash
terraform output webhook_url
```

**Output:**
```
webhook_url = "https://xxxxxxxxxx.execute-api.us-east-1.amazonaws.com/prod/webhook"
```

Set the webhook (bot will start receiving messages):

```bash
curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook?url=<WEBHOOK_URL>"
```

Replace:
- `<YOUR_BOT_TOKEN>` with your bot token
- `<WEBHOOK_URL>` with the webhook URL from Terraform output

**Verify webhook:**
```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getWebhookInfo"
```

### Step 6: Register Bot Commands

Set up the command menu in Telegram (makes commands appear when users type `/`):

```bash
python set_commands.py <YOUR_BOT_TOKEN>
```

Replace `<YOUR_BOT_TOKEN>` with your Telegram bot token.

**Expected output:**
```json
{
  "ok": true,
  "result": true,
  "description": "Commands set successfully"
}
```

This registers these commands in Telegram:
- start, help, menu, files, getfile, scan, scanurl, save, list, delete

### Step 7: Test the Bot

Open Telegram and send `/start` to your bot!

Try typing `/` to see the command menu appear automatically.

---

## Updating the Deployment

When you make changes to the code or configuration:

```bash
# Review changes
terraform plan

# Apply updates
terraform apply --auto-approve
```

Lambda function will automatically update when:
- Python code changes in `python/` directory
- Environment variables change
- Function configuration changes (timeout, memory, etc.)

---

## Destroying Infrastructure

### Complete Teardown

Remove all resources:

```bash
terraform destroy
```

Or skip confirmation:

```bash
terraform destroy --auto-approve
```

### Selective Destruction

Remove specific resources:

```bash
# Destroy only Lambda function
terraform destroy -target=module.lambda.aws_lambda_function.this

# Destroy S3 bucket (will fail if not empty)
terraform destroy -target=module.s3.aws_s3_bucket.this
```

### Pre-Destruction Checklist

Before destroying:

1. **Backup S3 files** (if needed):
   ```bash
   aws s3 sync s3://telegram-bot-files-storage-2025 ./backup/
   ```

2. **Export DynamoDB data** (if needed):
   ```bash
   aws dynamodb scan --table-name telegram-bot-user-data > backup-data.json
   ```

3. **Remove webhook** (prevents Telegram errors):
   ```bash
   curl -X POST "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/deleteWebhook"
   ```

4. **Check S3 bucket is empty** (force_destroy is enabled, but good to verify):
   ```bash
   aws s3 ls s3://telegram-bot-files-storage-2025
   ```

### Troubleshooting Destroy

**Error: S3 bucket not empty**
```bash
aws s3 rm s3://telegram-bot-files-storage-2025 --recursive
terraform destroy --auto-approve
```

**Error: DynamoDB table in use**
- Wait a few seconds and retry
- Check if any Lambda functions are still running

**Error: Secrets Manager secrets scheduled for deletion**
- Secrets have a 7-day recovery window by default
- To force immediate deletion:
  ```bash
  aws secretsmanager delete-secret --secret-id aws-academy-telegram-bot-token --force-delete-without-recovery
  aws secretsmanager delete-secret --secret-id aws-academy-virustotal-api-key --force-delete-without-recovery
  ```

---

## Bot Commands

The bot supports the following commands (type `/` in Telegram to see the command menu):

**Getting Started:**
- `/start` - Welcome message and introduction
- `/help` - Show all available commands with descriptions
- `/menu` - Display main menu with interactive buttons

**Text Data Management:**
- `/save <text>` - Save text data to DynamoDB
- `/list` - View all your saved text entries
- `/delete <number>` - Delete a text entry by number

**File Management:**
- Send any photo, video, or document to automatically upload it to S3
- `/files` - View all your uploaded files with pagination and refresh button
- `/getfile <number>` - Get a download link for a specific file (1-hour expiry)

**Security Scanning:**
- `/scan <number>` - Scan a file for viruses with VirusTotal
- `/scanurl <url>` - Scan a URL for threats with VirusTotal
- View detailed scan results with malicious/suspicious detection counts
- Click "View Full Report" button to see complete analysis on VirusTotal website

**Interactive Features:**
- Inline keyboards with buttons for file navigation
- Page through file lists with Previous/Next buttons
- Refresh file list to see latest uploads
- Direct download and scan actions from buttons
- External links to VirusTotal reports

---

## Project Structure Details

### Root Configuration Files

- **`main.tf`** - Orchestrates all modules, defines module calls
- **`variables.tf`** - Input variable definitions
- **`outputs.tf`** - Output values (webhook URL, resource names, ARNs)
- **`locals.tf`** - Local variables and common resource tags
- **`provider.tf`** - AWS provider and Terraform backend configuration
- **`terraform.tfvars`** - Variable values (gitignored)
- **`terraform.tfvars.example`** - Example variable values template

### State Files (Auto-generated)

- **`terraform.tfstate`** - Current state (gitignored)
- **`terraform.tfstate.backup`** - Previous state backup (gitignored)
- **`.terraform/`** - Provider plugins and module cache (gitignored)
- **`.terraform.lock.hcl`** - Provider version lock file (committed)

### Lambda Function Code

- **`python/index.py`** - Main Lambda handler with bot logic (1461 lines)
  - Telegram message handling and command routing
  - DynamoDB and S3 operations
  - VirusTotal API integration for file and URL scanning
  - Inline keyboard creation and callback query handling
  - Markdown formatting with special character escaping
  - Error handling and retry logic
- **`python/requirements.txt`** - Python dependencies
- **`python/boto3/`** - AWS SDK for Python (packaged)
- **`python/requests/`** - HTTP library (packaged)
- **`set_commands.py`** - Script to register bot commands with Telegram API

---

## Outputs Reference

After deployment, Terraform provides these outputs:

```bash
terraform output
```

| Output | Description | Example |
|--------|-------------|---------|
| `webhook_url` | Telegram webhook URL | `https://xxx.execute-api.us-east-1.amazonaws.com/prod/webhook` |
| `api_gateway_stage_url` | API Gateway base URL | `https://xxx.execute-api.us-east-1.amazonaws.com/prod` |
| `lambda_function_name` | Lambda function name | `telegrambotfunction` |
| `dynamodb_table_name` | DynamoDB table name | `telegram-bot-user-data` |
| `s3_bucket_name` | S3 bucket name | `telegram-bot-files-storage-2025` |
| `telegram_bot_token_secret_arn` | Secret ARN (sensitive) | `arn:aws:secretsmanager:...` |
| `virustotal_api_key_secret_arn` | Secret ARN (sensitive) | `arn:aws:secretsmanager:...` |

**View sensitive outputs:**
```bash
terraform output telegram_bot_token_secret_arn
terraform output virustotal_api_key_secret_arn
```

---

## Monitoring and Debugging

### CloudWatch Logs

View Lambda function logs:

```bash
# Tail logs in real-time
aws logs tail /aws/lambda/telegrambotfunction --follow

# View recent logs
aws logs tail /aws/lambda/telegrambotfunction --since 1h

# Filter for errors
aws logs tail /aws/lambda/telegrambotfunction --filter-pattern "ERROR"
```

### Lambda Function Metrics

Check function performance:

```bash
# View function configuration
aws lambda get-function --function-name telegrambotfunction

# View recent invocations
aws lambda get-function-configuration --function-name telegrambotfunction
```

### Verify Secrets

Check Secrets Manager:

```bash
# List all secrets
aws secretsmanager list-secrets

# View secret metadata (not the value)
aws secretsmanager describe-secret --secret-id aws-academy-telegram-bot-token
```

### S3 Bucket Status

Check stored files:

```bash
# List all files
aws s3 ls s3://telegram-bot-files-storage-2025 --recursive

# Check bucket size
aws s3 ls s3://telegram-bot-files-storage-2025 --recursive --summarize
```

### DynamoDB Data

Query user data:

```bash
# Scan table (careful with large datasets)
aws dynamodb scan --table-name telegram-bot-user-data

# Count items
aws dynamodb scan --table-name telegram-bot-user-data --select COUNT
```

---

## Cost Estimation

Approximate monthly costs (AWS us-east-1):

| Service | Usage | Cost |
|---------|-------|------|
| Lambda | 1000 requests/day, 512MB, 3s avg | ~$0.20 |
| API Gateway | 1000 requests/day | ~$0.04 |
| DynamoDB | On-demand, 1000 reads+writes/day | ~$0.50 |
| S3 | 1GB storage, 100 requests/day | ~$0.03 |
| Secrets Manager | 2 secrets | $0.80 |
| **Total** | | **~$1.60/month** |

> Free tier eligible services may reduce costs further for new AWS accounts.

---

## Troubleshooting

### Bot Not Responding

1. **Check webhook is set:**
   ```bash
   curl "https://api.telegram.org/bot<TOKEN>/getWebhookInfo"
   ```

2. **Check Lambda logs:**
   ```bash
   aws logs tail /aws/lambda/telegrambotfunction --follow
   ```

3. **Test Lambda directly:**
   ```bash
   aws lambda invoke --function-name telegrambotfunction --payload '{"test": true}' response.json
   ```

### Secrets Manager Errors

**Error: "Access Denied"**
- LabRole missing `secretsmanager:GetSecretValue` permission
- Check [IAM_REQUIREMENTS.md](IAM_REQUIREMENTS.md)

**Error: "Secret not found"**
- Verify secrets exist: `aws secretsmanager list-secrets`
- Check secret names match environment variable values

### VirusTotal Scan Failures

**Error: "API error: 401"**
- Invalid API key in `terraform.tfvars`
- Get new key from https://www.virustotal.com/

**Error: "File too large"**
- Free tier limit: 32MB per file
- Premium account needed for larger files

**Error: "Rate limit exceeded"**
- Free tier: 4 requests/minute, 500 requests/day
- Wait 60 seconds and retry

**Error: "View Full Report" button not working**
- Ensure latest code is deployed with correct VirusTotal URL format
- URL format: `https://www.virustotal.com/gui/file/{sha256_hash}`
- Run `terraform apply --auto-approve` to deploy updates

### Bot Commands Not Showing

**Commands not appearing when typing `/`**
- Run `python set_commands.py <YOUR_BOT_TOKEN>` to register commands
- Commands must be explicitly registered with Telegram API
- Verify success with: `curl "https://api.telegram.org/bot<TOKEN>/getMyCommands"`

### Markdown Parse Errors

**Error: "Can't parse entities"**
- Special characters in filenames (_*[`) must be escaped
- Already handled in code with `.replace('_', '\\_')` etc.
- If issue persists, check CloudWatch logs for specific byte offset

---

## Security Best Practices

✅ **Secrets in Secrets Manager** - API keys encrypted and not visible in Lambda console  
✅ **IAM Least Privilege** - LabRole has only necessary permissions  
✅ **S3 Encryption** - Files encrypted at rest  
✅ **User Isolation** - Each user's data isolated by user_id  
✅ **HTTPS Only** - All communication over TLS  
✅ **No Hardcoded Secrets** - All sensitive data in Secrets Manager  
✅ **Gitignore Sensitive Files** - `terraform.tfvars` and state files not committed  
✅ **Input Validation** - All user inputs validated before processing  
✅ **Error Handling** - Comprehensive error handling with retry logic  
✅ **Markdown Escaping** - Special characters properly escaped to prevent injection

---

## Technical Implementation Details

### Inline Keyboards
The bot uses Telegram's inline keyboard feature for interactive buttons:
- **Callback buttons**: For internal actions (pagination, refresh, file operations)
- **URL buttons**: For external links (VirusTotal reports)
- Callback data limited to 64 bytes by Telegram API

### VirusTotal Integration
- **File scanning**: Upload file to VirusTotal, get SHA256 hash and scan results
- **URL scanning**: Scan URLs for malicious content and phishing
- **Report URLs**: Direct links to full VirusTotal analysis pages
- **Rate limiting**: Free tier allows 4 requests/minute, 500/day

### Markdown Formatting
- Special characters (_*[`) escaped to prevent parse errors
- Retry logic without Markdown if parsing fails
- Comprehensive error logging for debugging

### File Management
- Pagination support for large file lists (5 files per page)
- Refresh button to update file list without re-navigating
- Edit mode for updating existing messages with buttons
- Presigned S3 URLs with 1-hour expiry for secure downloads

---

## Additional Documentation

- **[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** - Detailed deployment steps and testing
- **[IAM_REQUIREMENTS.md](IAM_REQUIREMENTS.md)** - Required IAM permissions for LabRole

---

## License

This project is licensed under the MIT License.

---

## Contributing

Contributions are welcome! Please open an issue or submit a pull request.

---

## Support

For issues or questions:
1. Check CloudWatch logs for errors
2. Review the troubleshooting section above
3. Open a GitHub issue with logs and error details
