# =======================================
# AWS Secrets Manager Resources
# =======================================

resource "aws_secretsmanager_secret" "telegram_bot_token" {
  name                    = "${var.environment}-telegram-bot-token"
  description             = "Telegram Bot API Token"
  recovery_window_in_days = 0
  tags                    = var.tags
}

resource "aws_secretsmanager_secret_version" "telegram_bot_token" {
  secret_id     = aws_secretsmanager_secret.telegram_bot_token.id
  secret_string = var.bot_token
}

resource "aws_secretsmanager_secret" "virustotal_api_key" {
  name                    = "${var.environment}-virustotal-api-key"
  description             = "VirusTotal API Key"
  recovery_window_in_days = 0
  tags                    = var.tags
}

resource "aws_secretsmanager_secret_version" "virustotal_api_key" {
  secret_id     = aws_secretsmanager_secret.virustotal_api_key.id
  secret_string = var.virustotal_api_key
}

resource "aws_secretsmanager_secret" "gemini_api_key" {
  name                    = "${var.environment}-gemini-api-key"
  description             = "Google Gemini API Key"
  recovery_window_in_days = 0
  tags                    = var.tags
}

resource "aws_secretsmanager_secret_version" "gemini_api_key" {
  secret_id     = aws_secretsmanager_secret.gemini_api_key.id
  secret_string = var.gemini_api_key
}
