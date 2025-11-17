variable "cluster_name" {
     type = string
}

variable "release_label" {
     type = string
}

variable "master_instance_type" {
     type = string
}

variable "core_instance_type" {
     type = string
}

variable "default_subnet_id" {
    type = string
    default = "" 
}

variable "s3_bucket_artifacts" {
  type        = string
  description = "Bucket de artefactos OFF"
  default     = "artifacts-off"
}

variable "s3_code_prefix" {
  type        = string
  description = "Prefix de la ruta de codigo en S3"
  default     = "code/proyecto-final-mdd"
}

variable "s3_config_path" {
  type        = string
  description = "Ruta del config.yaml en S3"
  default     = "s3://artifacts-off/config/config.yaml"
}
