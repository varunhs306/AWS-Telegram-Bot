# CloudWatch Log Group with retention
resource "aws_cloudwatch_log_group" "lambda" {
  name              = "/aws/lambda/${var.function_name}"
  retention_in_days = var.log_retention_days

  tags = var.tags
}

# Metric Filter: Capture ERROR logs
resource "aws_cloudwatch_log_metric_filter" "lambda_errors" {
  name           = "${var.function_name}-errors"
  log_group_name = aws_cloudwatch_log_group.lambda.name

  # Pattern matches JSON logs with level=ERROR
  pattern = "{ $.level = \"ERROR\" }"

  metric_transformation {
    name      = "ErrorCount"
    namespace = var.metric_namespace
    value     = "1"
    unit      = "Count"
  }
}

# CloudWatch Alarm: Alert on errors
resource "aws_cloudwatch_metric_alarm" "lambda_errors" {
  alarm_name          = "${var.function_name}-high-error-rate"
  alarm_description   = "Triggers when Lambda function has ≥1 error in 5 minutes"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = 1
  metric_name         = "ErrorCount"
  namespace           = var.metric_namespace
  period              = 300  # 5 minutes
  statistic           = "Sum"
  threshold           = 1
  treat_missing_data  = "notBreaching"

  # No dimensions - metric filter doesn't create dimensions

  # Optional: Add SNS topic ARN for email notifications
  alarm_actions = var.alarm_sns_topic_arn != "" ? [var.alarm_sns_topic_arn] : []
  ok_actions    = var.alarm_sns_topic_arn != "" ? [var.alarm_sns_topic_arn] : []

  tags = var.tags
}

# Additional Alarm: Lambda throttling
resource "aws_cloudwatch_metric_alarm" "lambda_throttles" {
  alarm_name          = "${var.function_name}-throttles"
  alarm_description   = "Triggers when Lambda function is throttled"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "Throttles"
  namespace           = "AWS/Lambda"
  period              = 60
  statistic           = "Sum"
  threshold           = 0
  treat_missing_data  = "notBreaching"

  dimensions = {
    FunctionName = var.function_name
  }

  alarm_actions = var.alarm_sns_topic_arn != "" ? [var.alarm_sns_topic_arn] : []

  tags = var.tags
}

# Additional Alarm: High duration (approaching timeout)
resource "aws_cloudwatch_metric_alarm" "lambda_duration" {
  alarm_name          = "${var.function_name}-high-duration"
  alarm_description   = "Triggers when Lambda duration approaches timeout (>50s)"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "Duration"
  namespace           = "AWS/Lambda"
  period              = 300
  statistic           = "Average"
  threshold           = 50000  # 50 seconds
  treat_missing_data  = "notBreaching"

  dimensions = {
    FunctionName = var.function_name
  }

  alarm_actions = var.alarm_sns_topic_arn != "" ? [var.alarm_sns_topic_arn] : []

  tags = var.tags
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

  depends_on = [aws_cloudwatch_log_group.lambda]
}
