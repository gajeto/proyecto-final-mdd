variable "vpc_id" {
  description = "VPC where EMR Studio will live"
  type        = string
}

variable "subnet_ids" {
  description = "Subnets for EMR Studio (must be in the VPC)"
  type        = list(string)
}

variable "studio_name" {
  description = "Name of the EMR Studio"
  type        = string
}

variable "studio_description" {
  description = "Description of the EMR Studio"
  type        = string
  default     = "EMR Studio created via Terraform"
}

variable "studio_s3_bucket" {
  description = "S3 bucket for EMR Studio artifacts"
  type        = string
}

# only needed for creating the EMR Studio service role
variable "tags" {
  description = "Tags for all Studio resources"
  type        = map(string)
  default     = {}
}

variable "cluster_master_sg_id" {
  description = "Security group ID of the EMR cluster master node"
  type        = string
}
