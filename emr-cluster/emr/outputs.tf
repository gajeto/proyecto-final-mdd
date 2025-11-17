output "cluster_id" {
  value = module.cluster.cluster_id
}

output "master_node_instance_id" {
  value       = try(local.master_ids[0], null)
}

output "managed_master_security_group_id" {
  description = "EMR-managed master security group ID"
  value       = module.cluster.managed_master_security_group_id
}
