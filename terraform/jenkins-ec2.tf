data "aws_ssm_parameter" "amazon_linux_2023" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-x86_64"
}

resource "aws_iam_role" "jenkins_ec2" {
  name = "mediflow-jenkins-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "jenkins_ec2" {
  name = "mediflow-jenkins-ec2-policy"
  role = aws_iam_role.jenkins_ec2.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ecr:GetAuthorizationToken"]
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "ecr:BatchCheckLayerAvailability",
          "ecr:InitiateLayerUpload",
          "ecr:UploadLayerPart",
          "ecr:CompleteLayerUpload",
          "ecr:PutImage"
        ]
        Resource = aws_ecr_repository.mediflow.arn
      },
      {
        Effect   = "Allow"
        Action   = ["eks:DescribeCluster"]
        Resource = aws_eks_cluster.mediflow.arn
      },
      {
        Effect   = "Allow"
        Action   = ["rds:DescribeDBInstances"]
        Resource = "*"
      },
      {
        Sid    = "ReadMediFlowDeploymentSecrets"
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ]
        Resource = [
          aws_db_instance.mediflow.master_user_secret[0].secret_arn,
          aws_secretsmanager_secret.mediflow_app_key.arn
        ]
      }
    ]
  })
}

resource "aws_iam_role_policy_attachment" "jenkins_ssm" {
  role       = aws_iam_role.jenkins_ec2.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_instance_profile" "jenkins_ec2" {
  name = "mediflow-jenkins-ec2-profile"
  role = aws_iam_role.jenkins_ec2.name
}

resource "aws_security_group" "jenkins_ec2" {
  name        = "mediflow-jenkins-ec2-sg"
  description = "Dedicated Jenkins EC2; administration through SSM only"
  vpc_id      = aws_vpc.mediflow.id

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "mediflow-jenkins-ec2-sg"
  }
}

resource "aws_vpc_security_group_ingress_rule" "jenkins_to_eks" {
  security_group_id            = aws_eks_cluster.mediflow.vpc_config[0].cluster_security_group_id
  referenced_security_group_id = aws_security_group.jenkins_ec2.id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
  description                  = "Jenkins EC2 to private EKS API"
}

resource "aws_eks_access_entry" "jenkins_ec2" {
  cluster_name  = aws_eks_cluster.mediflow.name
  principal_arn = aws_iam_role.jenkins_ec2.arn
  type          = "STANDARD"
}

resource "aws_eks_access_policy_association" "jenkins_ec2" {
  cluster_name  = aws_eks_cluster.mediflow.name
  principal_arn = aws_iam_role.jenkins_ec2.arn
  policy_arn    = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSAdminPolicy"

  access_scope {
    type       = "namespace"
    namespaces = ["default"]
  }

  depends_on = [aws_eks_access_entry.jenkins_ec2]
}

resource "aws_instance" "jenkins" {
  ami                         = data.aws_ssm_parameter.amazon_linux_2023.value
  instance_type               = "c7i-flex.large"
  subnet_id                   = aws_subnet.public[1].id
  associate_public_ip_address = true
  vpc_security_group_ids      = [aws_security_group.jenkins_ec2.id]
  iam_instance_profile        = aws_iam_instance_profile.jenkins_ec2.name

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 40
    encrypted             = true
    delete_on_termination = true
  }

  user_data = <<-SCRIPT
    #!/bin/bash
    set -euxo pipefail
    exec > >(tee /var/log/mediflow-jenkins-bootstrap.log | logger -t user-data -s 2>/dev/console) 2>&1

    dnf update -y
    dnf install -y java-21-amazon-corretto-headless docker git curl unzip jq tar gzip

    systemctl enable --now docker

    # AWS CLI v2
    cd /tmp
    curl -fsSLo awscliv2.zip https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip
    unzip -q awscliv2.zip
    ./aws/install

    # kubectl
    curl -fsSLo kubectl https://dl.k8s.io/release/v1.34.0/bin/linux/amd64/kubectl
    install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl

    # Helm
    curl -fsSLo get_helm.sh https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3
    chmod 700 get_helm.sh
    ./get_helm.sh

    # Trivy
    cat > /etc/yum.repos.d/trivy.repo <<'REPO'
    [trivy]
    name=Trivy repository
    baseurl=https://aquasecurity.github.io/trivy-repo/rpm/releases/$basearch/
    gpgcheck=0
    enabled=1
    REPO
    dnf install -y trivy

    # Jenkins LTS
    rpm --import https://pkg.jenkins.io/redhat-stable/jenkins.io-2023.key
    cat > /etc/yum.repos.d/jenkins.repo <<'REPO'
    [jenkins]
    name=Jenkins-stable
    baseurl=https://pkg.jenkins.io/redhat-stable
    gpgcheck=1
    REPO
    dnf install -y jenkins

    usermod -aG docker jenkins
    systemctl enable --now jenkins
    systemctl restart docker
    systemctl restart jenkins
  SCRIPT

  tags = {
    Name = "mediflow-jenkins"
    Role = "CI-CD"
  }

  depends_on = [
    aws_iam_role_policy.jenkins_ec2,
    aws_iam_role_policy_attachment.jenkins_ssm,
    aws_eks_access_policy_association.jenkins_ec2
  ]
}

output "jenkins_ec2_instance_id" {
  value = aws_instance.jenkins.id
}

output "jenkins_ec2_private_ip" {
  value = aws_instance.jenkins.private_ip
}

output "jenkins_ec2_instance_type" {
  value = aws_instance.jenkins.instance_type
}


# Persistent application signing key.
# The secret value is populated separately and is never stored in Terraform state.
resource "aws_secretsmanager_secret" "mediflow_app_key" {
  name                    = "mediflow/app-secret-key"
  description             = "Persistent production SECRET_KEY for MediFlow"
  recovery_window_in_days = 7

  tags = {
    Project = "MediFlow"
    Purpose = "ApplicationSecretKey"
  }
}
