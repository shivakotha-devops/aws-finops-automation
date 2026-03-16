terraform {
  required_version = ">= 1.5.0"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

locals {
  function_names = ["stop_resources", "start_resources"]
}

data "archive_file" "lambda" {
  for_each    = toset(local.function_names)
  type        = "zip"
  source_file = "${path.module}/../lambda/${each.key}.py"
  output_path = "${path.module}/${each.key}.zip"
}

resource "aws_lambda_function" "this" {
  for_each         = toset(local.function_names)
  function_name    = "${var.project}-${each.key}"
  filename         = data.archive_file.lambda[each.key].output_path
  source_code_hash = data.archive_file.lambda[each.key].output_base64sha256
  handler          = "${each.key}.lambda_handler"
  runtime          = "python3.12"
  role             = aws_iam_role.lambda.arn
  timeout          = 300

  environment {
    variables = {
      AWS_REGION   = var.aws_region
      TAG_KEY      = var.tag_key
      TAG_VALUE    = var.tag_value
      ENVIRONMENTS = join(",", var.environments)
    }
  }

  tags = var.tags
}

# Stop schedule — weekdays at 20:00 UTC and Friday at 20:00 UTC
resource "aws_cloudwatch_event_rule" "stop" {
  name                = "${var.project}-stop-schedule"
  description         = "Stop non-prod resources outside business hours"
  schedule_expression = "cron(0 20 ? * MON-FRI *)"
  tags                = var.tags
}

# Start schedule — weekdays at 07:30 UTC
resource "aws_cloudwatch_event_rule" "start" {
  name                = "${var.project}-start-schedule"
  description         = "Start non-prod resources before business hours"
  schedule_expression = "cron(30 7 ? * MON-FRI *)"
  tags                = var.tags
}

resource "aws_cloudwatch_event_target" "stop" {
  rule      = aws_cloudwatch_event_rule.stop.name
  target_id = "StopResources"
  arn       = aws_lambda_function.this["stop_resources"].arn
}

resource "aws_cloudwatch_event_target" "start" {
  rule      = aws_cloudwatch_event_rule.start.name
  target_id = "StartResources"
  arn       = aws_lambda_function.this["start_resources"].arn
}

resource "aws_lambda_permission" "stop" {
  statement_id  = "AllowEventBridgeStop"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.this["stop_resources"].function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.stop.arn
}

resource "aws_lambda_permission" "start" {
  statement_id  = "AllowEventBridgeStart"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.this["start_resources"].function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.start.arn
}

resource "aws_iam_role" "lambda" {
  name = "${var.project}-finops-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action    = "sts:AssumeRole"
      Effect    = "Allow"
      Principal = { Service = "lambda.amazonaws.com" }
    }]
  })
  tags = var.tags
}

resource "aws_iam_role_policy" "lambda" {
  name = "${var.project}-finops-lambda-policy"
  role = aws_iam_role.lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ec2:DescribeInstances", "ec2:StartInstances", "ec2:StopInstances", "ec2:CreateTags",
          "rds:DescribeDBInstances", "rds:StartDBInstance", "rds:StopDBInstance", "rds:ListTagsForResource",
          "eks:ListClusters", "eks:ListNodegroups", "eks:DescribeNodegroup",
          "eks:UpdateNodegroupConfig", "eks:TagResource",
          "logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"
        ]
        Resource = "*"
      }
    ]
  })
}
