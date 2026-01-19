output "rest_api_id" {
  description = "ID of the REST API"
  value       = aws_api_gateway_rest_api.this.id
}

output "stage_invoke_url" {
  description = "Invoke URL of the API stage"
  value       = aws_api_gateway_stage.this.invoke_url
}

output "webhook_url" {
  description = "Full webhook URL for Telegram"
  value       = "${aws_api_gateway_stage.this.invoke_url}/webhook"
}
