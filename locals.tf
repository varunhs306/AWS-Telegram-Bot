locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "terraform"
    Project     = "AWS-Telegram-Bot"
  }
}
