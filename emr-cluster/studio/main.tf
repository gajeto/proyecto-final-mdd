# IAM Role for EMR Studio (Service Role)

resource "aws_iam_role" "emr_studio_service" {
  name = "EmrStudioServiceRole-${var.studio_name}"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Service = "elasticmapreduce.amazonaws.com"
      }
      Action = "sts:AssumeRole"
    }]
  })

  tags = var.tags
}

resource "aws_iam_role_policy" "emr_studio_service_inline" {
  name = "EmrStudioServiceInline-${var.studio_name}"
  role = aws_iam_role.emr_studio_service.id

  policy = jsonencode({
    Version = "2012-10-17",
    Statement = [
      # EMR read-only to talk to the cluster
      {
        Sid    = "AllowEMRReadOnlyActions"
        Effect = "Allow"
        Action = [
          "elasticmapreduce:ListInstances",
          "elasticmapreduce:DescribeCluster",
          "elasticmapreduce:ListSteps"
        ]
        Resource = "*"
      },

      # ENI + SG permissions needed for the secure channel
      {
        Sid    = "AllowEC2ENIActionsAndPermissions"
        Effect = "Allow"
        Action = [
          "ec2:CreateNetworkInterface",
          "ec2:CreateNetworkInterfacePermission",
          "ec2:DeleteNetworkInterface",
          "ec2:DeleteNetworkInterfacePermission",
          "ec2:ModifyNetworkInterfaceAttribute",
          "ec2:AuthorizeSecurityGroupEgress",
          "ec2:AuthorizeSecurityGroupIngress",
          "ec2:RevokeSecurityGroupEgress",
          "ec2:CreateSecurityGroup",
          "ec2:DescribeSecurityGroups",
          "ec2:DescribeNetworkInterfaces",
          "ec2:DescribeTags",
          "ec2:DescribeInstances",
          "ec2:DescribeSubnets",
          "ec2:DescribeVpcs"
        ]
        Resource = "*"
      },

      # Tags on ENIs / SGs created by Studio 
      {
        Sid    = "AllowEC2CreateTags"
        Effect = "Allow"
        Action = [
          "ec2:CreateTags"
        ]
        Resource = "*"
      },

      # Optional: secrets for Git repos
      {
        Sid    = "AllowSecretsManagerRead"
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue"
        ]
        Resource = "*"
      },
    ]
  })
}


# Extra S3 access for EMR Studio
resource "aws_s3_bucket" "studio" {
  bucket = var.studio_s3_bucket

  tags = var.tags
}

resource "aws_iam_policy" "emr_studio_extra_s3" {
  name        = "EmrStudioExtraS3Access-${var.studio_name}"
  description = "S3 access for EMR Studio workspaces and logs"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "ObjectActions"
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject",
          "s3:DeleteObject"
        ]
        Resource = [
          "arn:aws:s3:::${aws_s3_bucket.studio.bucket}/*"
        ]
      },
      {
        Sid    = "BucketActions"
        Effect = "Allow"
        Action = [
          "s3:ListBucket",
          "s3:GetEncryptionConfiguration"
        ]
        Resource = [
          "arn:aws:s3:::${aws_s3_bucket.studio.bucket}"
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "emr_studio_service_extra_s3" {
  role       = aws_iam_role.emr_studio_service.name
  policy_arn = aws_iam_policy.emr_studio_extra_s3.arn
}


# Security Groups

resource "aws_security_group" "workspace" {
  name        = "emr-studio-workspace-sg-${var.studio_name}"
  description = "Workspace SG"
  vpc_id      = var.vpc_id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = var.tags
}

resource "aws_security_group" "engine" {
  name        = "emr-studio-engine-sg-${var.studio_name}"
  description = "Engine SG"
  vpc_id      = var.vpc_id

  ingress {
    from_port       = 0
    to_port         = 65535
    protocol        = "tcp"
    security_groups = [aws_security_group.workspace.id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = var.tags
}


# EMR Studio
resource "aws_emr_studio" "this" {
  name                        = var.studio_name
  description                 = var.studio_description
  auth_mode                   = "IAM"
  default_s3_location         = "s3://${aws_s3_bucket.studio.bucket}/studios/${var.studio_name}"
  vpc_id                      = var.vpc_id
  subnet_ids                  = var.subnet_ids
  service_role                = aws_iam_role.emr_studio_service.arn
  engine_security_group_id    = aws_security_group.engine.id
  workspace_security_group_id = aws_security_group.workspace.id

  tags = var.tags
}

resource "aws_security_group_rule" "workspace_to_master_egress" {
  type                     = "egress"
  security_group_id        = aws_security_group.workspace.id
  from_port                = 0
  to_port                  = 65535
  protocol                 = "tcp"
  source_security_group_id = var.cluster_master_sg_id
}
