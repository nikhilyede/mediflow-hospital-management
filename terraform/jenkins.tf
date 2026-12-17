# Dedicated IAM identity used by the Jenkins CI/CD pipeline.
resource "aws_iam_user" "jenkins" {
  name = "mediflow-jenkins"
}

# Jenkins can push images only to the MediFlow ECR repository.
resource "aws_iam_user_policy" "jenkins_ecr_push" {
  name = "mediflow-jenkins-ecr-push"
  user = aws_iam_user.jenkins.name

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "ECRAuthentication"
        Effect = "Allow"
        Action = [
          "ecr:GetAuthorizationToken"
        ]
        Resource = "*"
      },
      {
        Sid    = "PushMediFlowImages"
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
        Sid    = "DescribeMediFlowCluster"
        Effect = "Allow"
        Action = [
          "eks:DescribeCluster"
        ]
        Resource = aws_eks_cluster.mediflow.arn
      }
    ]
  })
}

# Register Jenkins as an authorized EKS IAM principal.
resource "aws_eks_access_entry" "jenkins" {
  cluster_name  = aws_eks_cluster.mediflow.name
  principal_arn = aws_iam_user.jenkins.arn
  type          = "STANDARD"
}

# Permit deployments only in the default namespace.
resource "aws_eks_access_policy_association" "jenkins" {
  cluster_name  = aws_eks_cluster.mediflow.name
  principal_arn = aws_iam_user.jenkins.arn

  policy_arn = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSAdminPolicy"

  access_scope {
    type       = "namespace"
    namespaces = ["default"]
  }

  depends_on = [
    aws_eks_access_entry.jenkins
  ]
}

output "jenkins_iam_user_arn" {
  description = "IAM user ARN used by the Jenkins CI/CD pipeline."
  value       = aws_iam_user.jenkins.arn
}
