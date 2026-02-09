# Package Lambda function
data "archive_file" "webhook_setter_zip" {
  type        = "zip"
  source_dir  = var.source_dir
  output_path = "${var.source_dir}/webhook_setter.zip"
  excludes    = ["webhook_setter.zip"]
}

# CloudWatch Log Group for webhook setter (Create BEFORE Lambda)
resource "aws_cloudwatch_log_group" "webhook_setter" {
  name              = "/aws/lambda/${var.function_name}"
  retention_in_days = 7

  tags = var.tags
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

  # Ensure log group exists before Lambda function
  depends_on = [aws_cloudwatch_log_group.webhook_setter]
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

# Cleanup orphaned log groups during destroy
resource "null_resource" "cleanup_log_group" {
  # This provisioner runs ONLY during destroy to clean up orphaned log groups
  provisioner "local-exec" {
    when    = destroy
    command = "python ${path.module}/cleanup.py /aws/lambda/${self.triggers.function_name} || exit 0"
  }

  triggers = {
    function_name = var.function_name
  }

  depends_on = [aws_lambda_function.webhook_setter]
}
