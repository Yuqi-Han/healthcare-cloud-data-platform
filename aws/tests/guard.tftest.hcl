mock_provider "aws" {}
mock_provider "archive" {}
run "guardrails" {
  command = plan
  assert {
    condition = aws_s3_bucket_public_access_block.private.block_public_policy && aws_s3_bucket_public_access_block.private.restrict_public_buckets && aws_s3_bucket_public_access_block.private.block_public_acls && aws_s3_bucket_public_access_block.private.ignore_public_acls
    error_message = "All four public access gates must be enabled."
  }
  assert {
    condition = aws_s3_bucket_versioning.history.versioning_configuration[0].status == "Enabled"
    error_message = "Object history required."
  }
  assert {
    condition = one(aws_s3_bucket_server_side_encryption_configuration.storage.rule).apply_server_side_encryption_by_default[0].sse_algorithm == "aws:kms"
    error_message = "Require a KMS key."
  }
  assert {
    condition = aws_athena_workgroup.review.configuration[0].bytes_scanned_cutoff_per_query <= 104857600
    error_message = "Exceeded the query ceiling."
  }
}
