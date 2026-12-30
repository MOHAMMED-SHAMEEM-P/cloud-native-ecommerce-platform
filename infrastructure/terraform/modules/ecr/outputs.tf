
output "repository_urls" {
  description = "URLs of all ECR repositories"
  value = {
    for service, repository in aws_ecr_repository.services :
    service => repository.repository_url
  }
}
