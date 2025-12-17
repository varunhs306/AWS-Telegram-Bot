# AWS Telegram Bot

A serverless Telegram bot deployed on AWS using Terraform. The bot allows users to store text data in DynamoDB and upload files to S3.

## Prerequisites

- [Terraform](https://www.terraform.io/downloads)
- [AWS CLI](https://aws.amazon.com/cli/) configured with appropriate credentials
- **Telegram Bot Token:** Create a bot via [BotFather](https://t.me/BotFather) on Telegram to get your bot token.

---

## Configuration

Before deploying, configure your Terraform variables:

1. **Copy the example variables file:**
   ```bash
   cp terraform.tfvars.example terraform.tfvars
   ```

2. **Edit `terraform.tfvars` with your values:**
   ```hcl
   bot_token           = "your-telegram-bot-token"
   s3_bucket_name      = "your-s3-bucket-name"
   dynamodb_table_name = "your-dynamodb-table-name"
   ```

### Variables Reference

| Variable | Description | Required |
|----------|-------------|----------|
| `bot_token` | Telegram Bot API Token (sensitive) | Yes |
| `s3_bucket_name` | S3 bucket name for file storage | Yes |
| `dynamodb_table_name` | DynamoDB table name for user data | Yes |

---

## Deployment

1. **Initialize Terraform:**
   ```bash
   terraform init
   ```

2. **Review the deployment plan:**
   ```bash
   terraform plan
   ```

3. **Deploy the infrastructure:**
   ```bash
   terraform apply
   ```

---

## Bot Commands

**Text Data Commands:**
- `/start` - Welcome message and help
- `/help` - Show available commands
- `/save <data>` - Save text data
- `/list` - View all saved text data
- `/delete <number>` - Delete a text entry by number

**File Commands:**
- Send any photo, video, or document to upload it
- `/files` - View all uploaded files
- `/getfile <number>` - Download a file by number
