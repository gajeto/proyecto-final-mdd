## SPARK CLUSTER ON EMR

terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"

  default_tags {
    tags = {
      Topic = "terraform"
      Owner = "gajeto"
    }
  }
}

# ------------------------
# 0) Choosing subnet
# ------------------------
data "aws_vpc" "default" {
  default = true
}

data "aws_subnets" "default_vpc_subnets" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.default.id]
  }
}

locals {
  cluster_subnet_id = data.aws_subnets.default_vpc_subnets.ids[0]
}

# ------------------------
# 1) EMR Cluster module
# ------------------------
module "emr" {
  source               = "./emr"
  cluster_name         = var.cluster_name
  release_label        = var.release_label
  master_instance_type = var.master_instance_type
  core_instance_type   = var.core_instance_type
  default_subnet_id    = local.cluster_subnet_id
}

# ------------------------
# 2) EMR Studio module
# ------------------------

output "emr_master_security_group_id" {
  value = module.emr.managed_master_security_group_id
}

module "emr_studio" {
  source           = "./studio"
  vpc_id           = data.aws_vpc.default.id
  subnet_ids       = [local.cluster_subnet_id]
  studio_name      = var.emr_studio_name
  studio_s3_bucket = var.emr_studio_s3_bucket

  cluster_master_sg_id = module.emr.managed_master_security_group_id
  
  tags = {
    Topic = "terraform"
    Owner = "gajeto"
  }
}

# EMR Cluster outputs
output "emr_cluster_id" {
  value = module.emr.cluster_id
}

output "emr_master_node_instance_id" {
  value = module.emr.master_node_instance_id
}

# EMR Studio outputs
output "emr_studio_id" {
  value = module.emr_studio.studio_id
}

output "emr_studio_url" {
  value = module.emr_studio.studio_url
}


