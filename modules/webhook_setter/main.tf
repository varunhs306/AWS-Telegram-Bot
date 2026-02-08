# Package Lambda function
data "archive_file" "webhook_setter_zip" {
  type        = "zip"
  source_dir  = var.source_dir
  output_path = "${var.source_dir}/webhook_setter.zip"
  excludes    = ["webhook_setter.zip"]
}

# Lambda function to set webhook
resource "aws_lambda_function" "webhook_setter" {
  filename         = data.archive_file.webhook_setter_zip.output_path
  function_name    = var.function_name
  role             = var.role_arn
  handler          = "index.lambda_handler"
  runtime          = "python3.13"
  timeout          = 30
  source_code_hash = data.archive_file.webhook_setter_zip.output_base64sha256

  environment {
    variables = {
      LOG_LEVEL = "INFO"
    }
  }

  tags = var.tags
}

# CloudWatch Log Group for webhook setter
resource "aws_cloudwatch_log_group" "webhook_setter" {
  name              = "/aws/lambda/${var.function_name}"
  retention_in_days = 7

  tags = var.tags
}

# Invoke Lambda to set webhook (runs on terraform apply)
data "aws_lambda_invocation" "set_webhook" {
  function_name = aws_lambda_function.webhook_setter.function_name

  input = jsonencode({
    webhook_url           = var.webhook_url
    bot_token_secret_name = var.bot_token_secret_name
  })

  # Force re-invocation when webhook URL changes
  depends_on = [aws_lambda_function.webhook_setter]
}
