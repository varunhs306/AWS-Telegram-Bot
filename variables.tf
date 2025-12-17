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
