# =======================================
# Secrets Module Outputs
# =======================================

output "telegram_bot_token_arn" {
  description = "ARN of Telegram Bot token secret"
  value       = aws_secretsmanager_secret.telegram_bot_token.arn
}

output "virustotal_api_key_arn" {
  description = "ARN of VirusTotal API key secret"
  value       = aws_secretsmanager_secret.virustotal_api_key.arn
}

output "telegram_bot_token_name" {
  description = "Name of Telegram Bot token secret"
  value       = aws_secretsmanager_secret.telegram_bot_token.name
}

output "virustotal_api_key_name" {
  description = "Name of VirusTotal API key secret"
  value       = aws_secretsmanager_secret.virustotal_api_key.name
}

output "gemini_api_key_arn" {
  description = "ARN of Gemini API key secret"
  value       = aws_secretsmanager_secret.gemini_api_key.arn
}

output "gemini_api_key_name" {
  description = "Name of Gemini API key secret"
  value       = aws_secretsmanager_secret.gemini_api_key.name
}
