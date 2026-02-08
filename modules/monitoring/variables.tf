variable "function_name" {
  description = "Name of the Lambda function to monitor"
  type        = string
}

variable "environment" {
  description = "Environment name (e.g., aws-academy)"
  type        = string
}

variable "log_retention_days" {
  description = "CloudWatch Logs retention period in days"
  type        = number
  default     = 14
}

variable "metric_namespace" {
  description = "CloudWatch metric namespace"
  type        = string
  default     = "TelegramBot/Lambda"
}

variable "alarm_sns_topic_arn" {
  description = "SNS topic ARN for alarm notifications (optional)"
  type        = string
  default     = ""
}

variable "tags" {
  description = "Tags to apply to monitoring resources"
  type        = map(string)
  default     = {}
}
