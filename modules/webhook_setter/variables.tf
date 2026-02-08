variable "function_name" {
  description = "Name of the webhook setter Lambda function"
  type        = string
  default     = "telegram-webhook-setter"
}

variable "role_arn" {
  description = "IAM role ARN for the Lambda function"
  type        = string
}

variable "source_dir" {
  description = "Path to the webhook setter Lambda source code"
  type        = string
}

variable "webhook_url" {
  description = "Telegram webhook URL (API Gateway endpoint)"
  type        = string
}

variable "bot_token_secret_name" {
  description = "Name of the Secrets Manager secret containing bot token"
  type        = string
}

variable "tags" {
  description = "Tags to apply to resources"
  type        = map(string)
  default     = {}
}
