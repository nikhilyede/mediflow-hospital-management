output "cluster_name" {
  value = aws_eks_cluster.mediflow.name
}

output "cluster_endpoint" {
  value = aws_eks_cluster.mediflow.endpoint
}

output "ecr_repository_url" {
  value = aws_ecr_repository.mediflow.repository_url
}

output "vpc_id" {
  value = aws_vpc.mediflow.id
}


output "rds_endpoint" {
  value = aws_db_instance.mediflow.address
}

output "rds_port" {
  value = aws_db_instance.mediflow.port
}

output "rds_database_name" {
  value = aws_db_instance.mediflow.db_name
}

output "rds_username" {
  value = aws_db_instance.mediflow.username
}

output "rds_master_secret_arn" {
  value     = aws_db_instance.mediflow.master_user_secret[0].secret_arn
  sensitive = true
}
