variable "bot_token" {
  description = "Telegram Bot API Token"
  type        = string
  sensitive   = true
}

variable "s3_bucket_name" {
  description = "S3 bucket name for file storage"
  type        = string
}

variable "dynamodb_table_name" {
  description = "DynamoDB table name for user data"
  type        = string
}

variable "environment" {
  description = "Environment name (e.g., dev, staging, prod)"
  type        = string
  default     = "aws-academy"
}

variable "virustotal_api_key" {
  description = "VirusTotal API Key for virus scanning"
  type        = string
  sensitive   = true
}

variable "gemini_api_key" {
  description = "Google Gemini API Key for AI chatbot"
  type        = string
  sensitive   = true
}
