# =======================================
# S3 Bucket
# =======================================
resource "aws_s3_bucket" "my_bucket1" {
  bucket = var.s3_bucket_name
  force_destroy = true

  tags = {
    Environment = "aws-academy"
    ManagedBy   = "terraform"
  }
}

# =======================================
# DynamoDB Table
# =======================================
resource "aws_dynamodb_table" "my_table1" {
  name           = var.dynamodb_table_name
  hash_key       = "user_id"
  range_key      = "timestamp"
  billing_mode = "PAY_PER_REQUEST"

  global_secondary_index {
    name            = "user_id_index"
    hash_key        = "user_id"
    projection_type = "ALL"
  }
  attribute {
    name = "user_id"
    type = "S"
  }

  attribute {
    name = "timestamp"
    type = "N"
  }

  tags = {
    Environment = "aws-academy"
    ManagedBy   = "terraform"
  }
}

# =======================================
# IAM Role - Use Pre-existing LabRole
# =======================================
data "aws_iam_role" "lab_role" {
  name = "LabRole"
}

data "archive_file" "zip_the_python_code" {
type        = "zip"
source_dir  = "./python"
output_path = "./python/pythonpackagesf1.zip"
}
 
resource "aws_lambda_function" "terraform_lambda_func" {
filename                       = data.archive_file.zip_the_python_code.output_path
function_name                  = "telegrambotfunction"
role                           = data.aws_iam_role.lab_role.arn
handler                        = "index.lambda_handler"
runtime                        = "python3.13"
timeout                        = 30
source_code_hash               = data.archive_file.zip_the_python_code.output_base64sha256


  environment {
    variables = {
      BOT_TOKEN      = var.bot_token
      DDB_TABLE_NAME = var.dynamodb_table_name
      S3_BUCKET_NAME = var.s3_bucket_name
    }
  }
}

# =======================================
# API Gateway for Telegram Webhook
# =======================================
resource "aws_api_gateway_rest_api" "telegram_api" {
  name        = "telegram-bot-api"
  description = "API Gateway for Telegram Bot Webhook"
}

resource "aws_api_gateway_resource" "webhook" {
  rest_api_id = aws_api_gateway_rest_api.telegram_api.id
  parent_id   = aws_api_gateway_rest_api.telegram_api.root_resource_id
  path_part   = "webhook"
}

resource "aws_api_gateway_method" "webhook_post" {
  rest_api_id   = aws_api_gateway_rest_api.telegram_api.id
  resource_id   = aws_api_gateway_resource.webhook.id
  http_method   = "POST"
  authorization = "NONE"
}

resource "aws_api_gateway_integration" "lambda_integration" {
  rest_api_id             = aws_api_gateway_rest_api.telegram_api.id
  resource_id             = aws_api_gateway_resource.webhook.id
  http_method             = aws_api_gateway_method.webhook_post.http_method
  integration_http_method = "POST"
  type                    = "AWS_PROXY"
  uri                     = aws_lambda_function.terraform_lambda_func.invoke_arn
}

resource "aws_api_gateway_deployment" "telegram_deployment" {
  depends_on  = [aws_api_gateway_integration.lambda_integration]
  rest_api_id = aws_api_gateway_rest_api.telegram_api.id

  lifecycle {
    create_before_destroy = true
  }
}

resource "aws_api_gateway_stage" "prod" {
  deployment_id = aws_api_gateway_deployment.telegram_deployment.id
  rest_api_id   = aws_api_gateway_rest_api.telegram_api.id
  stage_name    = "prod"
}

resource "aws_lambda_permission" "api_gateway" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.terraform_lambda_func.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.telegram_api.execution_arn}/*/*"
}

# =======================================
# Outputs
# =======================================
output "webhook_url" {
  value       = "${aws_api_gateway_stage.prod.invoke_url}/webhook"
  description = "Use this URL to set Telegram webhook: https://api.telegram.org/bot{BOT_TOKEN}/setWebhook?url={this_value}"
}
