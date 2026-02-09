# =======================================
# Secrets Module Variables
# =======================================

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "bot_token" {
  description = "Telegram Bot API Token"
  type        = string
  sensitive   = true
}

variable "virustotal_api_key" {
  description = "VirusTotal API Key"
  type        = string
  sensitive   = true
}

variable "gemini_api_key" {
  description = "Google Gemini API Key"
  type        = string
  sensitive   = true
}

variable "tags" {
  description = "Common tags"
  type        = map(string)
  default     = {}
}
