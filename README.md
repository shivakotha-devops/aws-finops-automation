# aws-finops-automation

AWS cost optimisation framework using Lambda and EventBridge to automatically start/stop non-production environments on a schedule. Achieved 22% reduction in monthly AWS spend by eliminating idle resource costs outside business hours.

## How It Works

```
EventBridge Schedule (Mon-Fri 07:30) → Lambda → Start Dev/Staging Resources
EventBridge Schedule (Mon-Fri 20:00) → Lambda → Stop Dev/Staging Resources
EventBridge Schedule (Fri 20:00)     → Lambda → Stop all non-prod
EventBridge Schedule (Mon 07:00)     → Lambda → Start all non-prod
```

## Resources Managed

- EC2 instances (tagged `AutoStop=true`)
- RDS instances (tagged `AutoStop=true`)
- EKS managed node groups (scale to 0 / restore desired count)
- ECS services (scale to 0 / restore desired count)

## Cost Savings

| Environment | Before | After | Saving |
|-------------|--------|-------|--------|
| Dev | 24/7 | Weekdays 08:00–20:00 | ~58% |
| Staging | 24/7 | Weekdays 07:30–21:00 | ~55% |
| QA | 24/7 | On-demand only | ~70% |

**Overall monthly saving: ~22% of total AWS bill**

## Structure

```
aws-finops-automation/
├── lambda/
│   ├── stop_resources.py      # Stop all tagged resources
│   ├── start_resources.py     # Start all tagged resources
│   └── requirements.txt
├── terraform/
│   ├── main.tf                # Lambda + EventBridge + IAM
│   ├── variables.tf
│   └── outputs.tf
└── README.md
```

## Tagging Strategy

Tag any resource with `AutoStop=true` to include it in the automation:

```bash
aws ec2 create-tags --resources i-1234567890 --tags Key=AutoStop,Value=true Key=Environment,Value=dev
```

## Deploy

```bash
cd terraform
terraform init
terraform apply
```

## Author

Shiva Kumar Reddy Kotha — [linkedin.com/in/shiva-kotha](https://linkedin.com/in/shiva-kotha)
