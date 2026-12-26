variable "prefix" {
  type = string
}
resource "aws_kms_key" "lake" {
  description = "Synthetic claims object key"
  enable_key_rotation = true
  deletion_window_in_days = 30
}
resource "aws_sns_topic" "alerts" {
  name = format("%s-failures", var.prefix)
}
output "key" {
  value = aws_kms_key.lake.arn
}
output "topic" {
  value = aws_sns_topic.alerts.arn
}
