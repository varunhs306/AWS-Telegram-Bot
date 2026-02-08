output "lambda_function_arn" {
  description = "ARN of the webhook setter Lambda function"
  value       = aws_lambda_function.webhook_setter.arn
}

output "lambda_function_name" {
  description = "Name of the webhook setter Lambda function"
  value       = aws_lambda_function.webhook_setter.function_name
}

output "invocation_result" {
  description = "Result of the webhook setter invocation"
  value       = jsondecode(data.aws_lambda_invocation.set_webhook.result)
}

output "webhook_set_successfully" {
  description = "Whether the webhook was set successfully"
  value       = try(jsondecode(jsondecode(data.aws_lambda_invocation.set_webhook.result).body).success, false)
}
