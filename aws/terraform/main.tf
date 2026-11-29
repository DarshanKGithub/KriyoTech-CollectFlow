resource "aws_cloudwatch_metric_alarm" "frontend_cpu_high" {
  alarm_name          = "kriyopay-${var.environment}-frontend-cpu-high"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/ECS"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  alarm_description   = "Frontend CPU utilization is high"

  dimensions = {
    ClusterName = aws_ecs_cluster.main.name
    ServiceName = "kriyopay-frontend-${var.environment}"
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "frontend_memory_high" {
  alarm_name          = "kriyopay-${var.environment}-frontend-memory-high"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "MemoryUtilization"
  namespace           = "AWS/ECS"
  period              = 300
  statistic           = "Average"
  threshold           = 85
  alarm_description   = "Frontend memory utilization is high"

  dimensions = {
    ClusterName = aws_ecs_cluster.main.name
    ServiceName = "kriyopay-frontend-${var.environment}"
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "rds_cpu_high" {
  alarm_name          = "kriyopay-${var.environment}-rds-cpu-high"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/RDS"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  alarm_description   = "RDS CPU utilization is high"

  dimensions = {
    DBInstanceIdentifier = aws_db_instance.postgres.id
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "rds_storage_low" {
  alarm_name          = "kriyopay-${var.environment}-rds-storage-low"
  comparison_operator = "LessThanThreshold"
  evaluation_periods  = 1
  metric_name         = "FreeStorageSpace"
  namespace           = "AWS/RDS"
  period              = 300
  statistic           = "Average"
  threshold           = 5368709120
  alarm_description   = "RDS free storage space is low (< 5GB)"

  dimensions = {
    DBInstanceIdentifier = aws_db_instance.postgres.id
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "redis_cpu_high" {
  alarm_name          = "kriyopay-${var.environment}-redis-cpu-high"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "CPUUtilization"
  namespace           = "AWS/ElastiCache"
  period              = 300
  statistic           = "Average"
  threshold           = 80
  alarm_description   = "Redis CPU utilization is high"

  dimensions = {
    ReplicationGroup = aws_elasticache_replication_group.redis.replication_group_id
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "redis_memory_high" {
  alarm_name          = "kriyopay-${var.environment}-redis-memory-high"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "DatabaseMemoryUsagePercentage"
  namespace           = "AWS/ElastiCache"
  period              = 300
  statistic           = "Average"
  threshold           = 85
  alarm_description   = "Redis memory utilization is high"

  dimensions = {
    ReplicationGroup = aws_elasticache_replication_group.redis.replication_group_id
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "alb_5xx_high" {
  alarm_name          = "kriyopay-${var.environment}-alb-5xx-high"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "HTTPCode_Target_5XX_Count"
  namespace           = "AWS/ApplicationELB"
  period              = 300
  statistic           = "Sum"
  threshold           = 10
  alarm_description   = "ALB 5XX errors are high"

  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "alb_latency_high" {
  alarm_name          = "kriyopay-${var.environment}-alb-latency-high"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 2
  metric_name         = "TargetResponseTime"
  namespace           = "AWS/ApplicationELB"
  period              = 300
  statistic           = "Average"
  threshold           = 2
  alarm_description   = "ALB target response time is high"

  dimensions = {
    LoadBalancer = aws_lb.main.arn_suffix
  }

  alarm_actions = [aws_sns_topic.alerts.arn]
}

# ===========================================
# SNS Topic for Alerts
# ===========================================
resource "aws_sns_topic" "alerts" {
  name = "kriyopay-${var.environment}-alerts"

  tags = {
    Name = "kriyopay-${var.environment}-alerts"
  }
}

resource "aws_sns_topic_subscription" "alerts_email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# ===========================================
# ECS Task Definitions
# ===========================================
data "template_file" "backend_task_def" {
  template = file("${path.module}/task-definitions/backend-${var.environment}.json")

  vars = {
    ECR_REGISTRY           = "${var.account_id}.dkr.ecr.${var.aws_region}.amazonaws.com"
    ACCOUNT_ID             = var.account_id
    AWS_REGION             = var.aws_region
    REDIS_ENDPOINT         = aws_elasticache_replication_group.redis.primary_endpoint_address
    DB_HOST                = aws_db_instance.postgres.endpoint
    REDIS_AUTH_TOKEN       = var.redis_auth_token
    SENTRY_DSN             = var.sentry_dsn
    STORAGE_BUCKET_NAME    = aws_s3_bucket.storage.bucket
    GOOGLE_MAPS_ROUTES_API_KEY = var.google_maps_routes_api_key
    FLEET_GPS_WEBHOOK_SECRET = var.fleet_gps_webhook_secret
    FLEET_TRACCAR_FORWARD_SECRET = var.fleet_traccar_forward_secret
  }
}

resource "aws_ecs_task_definition" "backend" {
  family                   = "kriyopay-backend-${var.environment}"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = var.backend_cpu
  memory                   = var.backend_memory
  execution_role_arn       = aws_iam_role.ecs_task_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn
  container_definitions    = data.template_file.backend_task_def.rendered
}

data "template_file" "frontend_task_def" {
  template = file("${path.module}/task-definitions/frontend-${var.environment}.json")

  vars = {
    ECR_REGISTRY                    = "${var.account_id}.dkr.ecr.${var.aws_region}.amazonaws.com"
    GOOGLE_MAPS_ROUTES_API_KEY      = var.google_maps_routes_api_key
    FLEET_GPS_WEBHOOK_SECRET        = var.fleet_gps_webhook_secret
    FLEET_TRACCAR_FORWARD_SECRET    = var.fleet_traccar_forward_secret
  }
}

resource "aws_ecs_task_definition" "frontend" {
  family                   = "kriyopay-frontend-${var.environment}"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = var.frontend_cpu
  memory                   = var.frontend_memory
  execution_role_arn       = aws_iam_role.ecs_task_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn
  container_definitions    = data.template_file.frontend_task_def.rendered
}

data "template_file" "migrate_task_def" {
  template = file("${path.module}/task-definitions/migrate-${var.environment}.json")

  vars = {
    ECR_REGISTRY = "${var.account_id}.dkr.ecr.${var.aws_region}.amazonaws.com"
    ACCOUNT_ID   = var.account_id
    AWS_REGION   = var.aws_region
    REDIS_ENDPOINT = aws_elasticache_replication_group.redis.primary_endpoint_address
    DB_HOST      = aws_db_instance.postgres.endpoint
  }
}

resource "aws_ecs_task_definition" "migrate" {
  family                   = "kriyopay-migrate-${var.environment}"
  network_mode             = "awsvpc"
  requires_compatibilities = ["FARGATE"]
  cpu                      = "1024"
  memory                   = "2048"
  execution_role_arn       = aws_iam_role.ecs_task_execution.arn
  task_role_arn            = aws_iam_role.ecs_task.arn
  container_definitions    = data.template_file.migrate_task_def.rendered
}

# ===========================================
# IAM Roles
# ===========================================
resource "aws_iam_role" "ecs_task_execution" {
  name = "kriyopay-${var.environment}-ecs-task-execution"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "ecs-tasks.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "ecs_task_execution" {
  role = aws_iam_role.ecs_task_execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "ecr:GetAuthorizationToken",
          "ecr:BatchCheckLayerAvailability",
          "ecr:GetDownloadUrlForLayer",
          "ecr:BatchGetImage"
        ],
        Resource = "*"
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ],
        Resource = [
          "arn:aws:logs:${var.aws_region}:${var.account_id}:log-group:/ecs/kriyopay-*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ],
        Resource = [
          "arn:aws:secretsmanager:${var.aws_region}:${var.account_id}:secret:kriyopay/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "ssm:GetParameters",
          "ssm:GetParameter"
        ],
        Resource = [
          "arn:aws:ssm:${var.aws_region}:${var.account_id}:parameter/kriyopay/*"
        ]
      }
    ]
  })
}

resource "aws_iam_role" "ecs_task" {
  name = "kriyopay-${var.environment}-ecs-task"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "ecs-tasks.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "ecs_task" {
  role = aws_iam_role.ecs_task.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "secretsmanager:GetSecretValue",
          "secretsmanager:DescribeSecret"
        ],
        Resource = [
          "arn:aws:secretsmanager:${var.aws_region}:${var.account_id}:secret:kriyopay/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "ssm:GetParameters",
          "ssm:GetParameter"
        ],
        Resource = [
          "arn:aws:ssm:${var.aws_region}:${var.account_id}:parameter/kriyopay/*"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:ListBucket"
        ],
        Resource = [
          "arn:aws:s3:::${aws_s3_bucket.storage.bucket}",
          "arn:aws:s3:::${aws_s3_bucket.storage.bucket}/*"
        ],
        Condition = {
          StringEquals = {
            "aws:ResourceAccount" = var.account_id
          }
        }
      },
      {
        Effect = "Allow"
        Action = [
          "rds-db:connect"
        ],
        Resource = [
          "arn:aws:rds-db:${var.aws_region}:${var.account_id}:dbuser:*/kriyopay"
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ],
        Resource = [
          "arn:aws:logs:${var.aws_region}:${var.account_id}:log-group:/ecs/kriyopay-*"
        ]
      }
    ]
  })
}

# ===========================================
# Outputs
# ===========================================
output "vpc_id" {
  value = module.vpc.vpc_id
}

output "alb_dns_name" {
  value = aws_lb.main.dns_name
}

output "alb_zone_id" {
  value = aws_lb.main.zone_id
}

output "rds_endpoint" {
  value = aws_db_instance.postgres.endpoint
}

output "redis_endpoint" {
  value = aws_elasticache_replication_group.redis.primary_endpoint_address
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "ecs_task_execution_role_arn" {
  value = aws_iam_role.ecs_task_execution.arn
}

output "ecs_task_role_arn" {
  value = aws_iam_role.ecs_task.arn
}

output "s3_storage_bucket" {
  value = aws_s3_bucket.storage.bucket
}

output "ecs_cluster_arn" {
  value = aws_ecs_cluster.main.arn
}

output "alb_arn" {
  value = aws_lb.main.arn
}