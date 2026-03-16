variable "project" {
  description = "Project name prefix"
  type        = string
  default     = "finops"
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "eu-west-2"
}

variable "tag_key" {
  description = "Tag key to identify resources for auto stop/start"
  type        = string
  default     = "AutoStop"
}

variable "tag_value" {
  description = "Tag value to identify resources for auto stop/start"
  type        = string
  default     = "true"
}

variable "environments" {
  description = "List of non-production environment names to manage"
  type        = list(string)
  default     = ["dev", "staging", "qa"]
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    ManagedBy = "terraform"
    Project   = "finops-automation"
  }
}
