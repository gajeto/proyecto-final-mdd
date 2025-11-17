output "studio_id" {
  description = "ID of the EMR Studio"
  value       = aws_emr_studio.this.id
}

output "studio_url" {
  description = "URL to open the EMR Studio"
  value       = aws_emr_studio.this.url
}

output "workspace_security_group_id" {
  description = "Security group ID for EMR Studio workspace"
  value       = aws_security_group.workspace.id
}

output "engine_security_group_id" {
  description = "Security group ID for EMR Studio engine"
  value       = aws_security_group.engine.id
}

output "service_role_arn" {
  description = "IAM service role ARN used by EMR Studio"
  value       = aws_iam_role.emr_studio_service.arn
}

output "session_policy_arn" {
  description = "Session policy ARN attached via session mapping"
  value       = aws_iam_policy.emr_studio_extra_s3.arn
}
