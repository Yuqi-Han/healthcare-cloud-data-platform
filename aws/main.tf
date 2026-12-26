terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source = "hashicorp/archive"
      version = "~> 2.5"
    }
  }
}
provider "aws" {
  region = "us-east-1"
}
variable "prefix" {
  type = string
  default = "claims_lab"
  validation {
    condition = can(regex("^[a-z][a-z0-9_]{2,22}$", var.prefix))
    error_message = "Use 3 to 23 lowercase letters, digits or underscores starting with a letter."
  }
}
resource "aws_s3_bucket" "lake" {
  bucket_prefix = "synthetic-claims-"
}
resource "aws_s3_bucket_public_access_block" "private" {
  bucket = aws_s3_bucket.lake.id
  block_public_acls = true
  block_public_policy = true
  ignore_public_acls = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "history" {
  bucket = aws_s3_bucket.lake.id
  versioning_configuration {
    status = "Enabled"
  }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "storage" {
  bucket = aws_s3_bucket.lake.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
      kms_master_key_id = module.guard.key
    }
  }
}
resource "aws_glue_catalog_database" "claims" {
  name = var.prefix
}
resource "aws_glue_catalog_table" "spend" {
  database_name = aws_glue_catalog_database.claims.name
  name = "approved_spending"
  table_type = "EXTERNAL_TABLE"
  parameters = { classification = "parquet", EXTERNAL = "TRUE" }
  storage_descriptor {
    location = format("s3://%s/gold/",aws_s3_bucket.lake.id)
    input_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
    ser_de_info {
      serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe"
    }
    dynamic "columns" {
      for_each = ["period","region","service","claims","paid_cents","allowed_cents","difference_cents"]
      content {
        name = columns.value
        type = columns.key < 3 ? "string" : "bigint"
      }
    }
  }
}
resource "aws_athena_workgroup" "review" {
  name = var.prefix
  configuration {
    enforce_workgroup_configuration = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query = 104857600
    result_configuration {
      output_location = format("s3://%s/results/",aws_s3_bucket.lake.id)
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
}
resource "aws_iam_role" "role" {
  for_each = toset(["states","lambda"])
  name_prefix = format("%s-%s-",var.prefix,each.key)
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{Effect="Allow",Action="sts:AssumeRole",Principal={Service=format("%s.amazonaws.com",each.key)}}]
  })
}
data "archive_file" "gate" {
  type = "zip"
  source_file = format("%s/gate.py",path.module)
  output_path = format("%s/gate.zip",path.module)
}
resource "aws_lambda_function" "validate" {
  function_name = var.prefix
  role = aws_iam_role.role["lambda"].arn
  filename = data.archive_file.gate.output_path
  source_code_hash = data.archive_file.gate.output_base64sha256
  handler = "gate.handler"
  runtime = "python3.12"
}
resource "aws_iam_role_policy" "invoke" {
  role = aws_iam_role.role["states"].id
  policy = jsonencode({
    Version="2012-10-17"
    Statement=[{Effect="Allow",Action="lambda:InvokeFunction",Resource=aws_lambda_function.validate.arn}]
  })
}
resource "aws_sfn_state_machine" "review" {
  name = var.prefix
  role_arn = aws_iam_role.role["states"].arn
  depends_on = [aws_iam_role_policy.invoke]
  definition = jsonencode({
    StartAt="Check"
    States={
      Check={Type="Task",Resource=aws_lambda_function.validate.arn,Next="Route"}
      Route={Type="Choice",Choices=[{Variable="$.approved",BooleanEquals=true,Next="Pass"}],Default="Hold"}
      Hold={Type="Fail",Error="LedgerMismatch"}
      Pass={Type="Succeed"}
    }
  })
}
resource "aws_cloudwatch_metric_alarm" "failure" {
  alarm_name = format("%s-release-blocked",var.prefix)
  alarm_actions = [module.guard.topic]
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods = 1
  metric_name = "ExecutionsFailed"
  namespace = "AWS/States"
  period = 300
  statistic = "Sum"
  threshold = 1
  treat_missing_data = "notBreaching"
  dimensions = { StateMachineArn=aws_sfn_state_machine.review.arn }
}
module "guard" {
  source = "./modules/guard"
  prefix = var.prefix
}
resource "aws_cloudwatch_event_rule" "delivery" {
  name = format("%s-object-review",var.prefix)
  event_pattern = jsonencode({
    source = ["aws.s3"]
    "detail-type" = ["Object Created"]
    detail = {bucket={name=[aws_s3_bucket.lake.id]},object={key=[{prefix="gold/"}]}}
  })
}
resource "aws_s3_bucket_notification" "events" {
  bucket = aws_s3_bucket.lake.id
  eventbridge = true
}
resource "aws_cloudwatch_event_target" "notice" {
  rule = aws_cloudwatch_event_rule.delivery.name
  arn = module.guard.topic
  input = jsonencode({review="Check the new synthetic gold snapshot"})
}
resource "aws_sns_topic_policy" "notify" {
  arn = module.guard.topic
  policy = jsonencode({
    Version="2012-10-17"
    Statement=[for pair in [{principal="events.amazonaws.com",source=aws_cloudwatch_event_rule.delivery.arn},{principal="cloudwatch.amazonaws.com",source=aws_cloudwatch_metric_alarm.failure.arn}] :
      { Effect="Allow",Principal={Service=pair.principal},Action="sns:Publish",Resource=module.guard.topic,Condition={ArnEquals={"aws:SourceArn"=pair.source}} }]
  })
}
