variable "region" {
    default = "us-east-1" 
}

variable "cluster_name" {
    default = "emr-cluster-ssm" 
}

variable "release_label" {
    default = "emr-7.10.0" 
}

variable "master_instance_type" {
    default = "m5.xlarge" 
}

variable "core_instance_type" {
    default = "m5.2xlarge" 
}

# NEW – EMR Studio
variable "emr_studio_name" {
  description = "Name for EMR Studio"
  type        = string
  default     = "off-dev"
}

variable "emr_studio_s3_bucket" {
  description = "S3 bucket for EMR Studio artifacts"
  type        = string
  default     = "off-mdd-artifacts"
}
