# =======================================
# S3 Module
# =======================================
module "s3" {
  source = "./modules/s3"

  bucket_name   = var.s3_bucket_name
  force_destroy = true
  tags          = local.common_tags
}

# =======================================
# DynamoDB Module
# =======================================
module "dynamodb" {
  source = "./modules/dynamodb"

  table_name   = var.dynamodb_table_name
  hash_key     = "user_id"
  range_key    = "timestamp"
  billing_mode = "PAY_PER_REQUEST"
  tags         = local.common_tags
}

# =======================================
# Secrets Manager Module
# =======================================
module "secrets" {
  source = "./modules/secrets"

  environment        = var.environment
  bot_token          = var.bot_token
  virustotal_api_key = var.virustotal_api_key
  gemini_api_key     = var.gemini_api_key
  tags               = local.common_tags
}

# =======================================
# IAM Role - Use Pre-existing LabRole
# =======================================
data "aws_iam_role" "lab_role" {
  name = "LabRole"
}

# =======================================
# Monitoring Module (Create log group BEFORE Lambda)
# =======================================
module "monitoring" {
  source = "./modules/monitoring"

  function_name      = "telegrambotfunction"
  environment        = var.environment
  log_retention_days = 14
  metric_namespace   = "TelegramBot/Lambda"

  # Optional: Add SNS topic ARN for email alerts
  # alarm_sns_topic_arn = aws_sns_topic.alerts.arn

  tags = local.common_tags
}

# =======================================
# Lambda Module
# =======================================
module "lambda" {
  source = "./modules/lambda"

  function_name = "telegrambotfunction"
  role_arn      = data.aws_iam_role.lab_role.arn
  handler       = "index.lambda_handler"
  runtime       = "python3.13"
  timeout       = 120
  source_dir    = "./python"

  environment_variables = {
    SECRET_TELEGRAM_BOT_TOKEN = module.secrets.telegram_bot_token_name
    SECRET_VIRUSTOTAL_API_KEY = module.secrets.virustotal_api_key_name
    SECRET_GEMINI_API_KEY     = module.secrets.gemini_api_key_name
    DDB_TABLE_NAME            = var.dynamodb_table_name
    S3_BUCKET_NAME            = var.s3_bucket_name
  }

  tags = local.common_tags

  # Ensure log group is created before Lambda
  depends_on = [module.monitoring]
}

# =======================================
# API Gateway Module
# =======================================
module "api_gateway" {
  source = "./modules/api_gateway"

  api_name             = "telegram-bot-api"
  stage_name           = "prod"
  lambda_invoke_arn    = module.lambda.invoke_arn
  lambda_function_name = module.lambda.function_name
  tags                 = local.common_tags
}

# =======================================
# Webhook Setter Module (Automated)
# =======================================
module "webhook_setter" {
  source = "./modules/webhook_setter"

  function_name          = "telegram-webhook-setter"
  role_arn               = data.aws_iam_role.lab_role.arn
  source_dir             = "./webhook_setter"
  webhook_url            = module.api_gateway.webhook_url
  bot_token_secret_name  = module.secrets.telegram_bot_token_name

  tags = local.common_tags

  # Ensure API Gateway is ready before setting webhook
  depends_on = [module.api_gateway]
}
