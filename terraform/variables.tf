variable "aws_region" {
  type    = string
  default = "us-east-1"
}

variable "project_name" {
  type    = string
  default = "mediflow"
}

variable "cluster_name" {
  type    = string
  default = "mediflow-eks"
}

variable "node_instance_type" {
  type    = string
  default = "c7i-flex.large"
}

variable "cluster_endpoint_public_access_cidrs" {
  type = list(string)
}


variable "db_instance_class" {
  type    = string
  default = "db.t3.micro"
}

variable "db_name" {
  type    = string
  default = "mediflow"
}

variable "db_username" {
  type    = string
  default = "mediflowadmin"
}
