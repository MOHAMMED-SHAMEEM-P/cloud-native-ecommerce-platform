
locals {
  service_names = toset([
    "product-service",
    "user-service",
    "order-service",
    "inventory-service",
    "notification-service"
  ])
}

resource "aws_ecr_repository" "services" {
  for_each = local.service_names

  name                 = "${var.project_name}-${var.environment}-${each.value}"
  image_tag_mutability = "MUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }

  encryption_configuration {
    encryption_type = "AES256"
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
    Service     = each.value
  }
}
