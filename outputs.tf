output "webhook_url" {
  description = "Full webhook URL for Telegram bot configuration"
  value       = module.api_gateway.webhook_url
}

output "api_gateway_stage_url" {
  description = "API Gateway stage invoke URL"
  value       = module.api_gateway.stage_invoke_url
}

output "lambda_function_name" {
  description = "Lambda function name"
  value       = module.lambda.function_name
}

output "dynamodb_table_name" {
  description = "DynamoDB table name"
  value       = module.dynamodb.table_name
}

output "s3_bucket_name" {
  description = "S3 bucket name for file storage"
  value       = module.s3.bucket_name
}

output "telegram_bot_token_secret_arn" {
  description = "ARN of Telegram Bot Token secret in Secrets Manager"
  value       = module.secrets.telegram_bot_token_arn
  sensitive   = true
}

output "virustotal_api_key_secret_arn" {
  description = "ARN of VirusTotal API Key secret in Secrets Manager"
  value       = module.secrets.virustotal_api_key_arn
  sensitive   = true
}

output "webhook_configured" {
  description = "Whether the Telegram webhook was successfully configured"
  value       = module.webhook_setter.webhook_set_successfully
}

output "webhook_setter_result" {
  description = "Result from the webhook setter Lambda invocation"
  value       = module.webhook_setter.invocation_result
}
