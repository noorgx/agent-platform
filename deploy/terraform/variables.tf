variable "name" {
  type    = string
  default = "kestrel-agents"
}

variable "location" {
  type    = string
  default = "westeurope"
}

variable "image_tag" {
  type        = string
  description = "Tag of the app image in the registry (api and tool servers share one image)."
  default     = "0.1.0"
}

variable "langfuse_host" {
  type        = string
  description = "Langfuse endpoint. Default: Langfuse Cloud EU (see ADR 0004)."
  default     = "https://cloud.langfuse.com"
}

variable "allowed_ingress_cidrs" {
  type        = list(string)
  description = "Who may reach the public API (office egress IPs, or the front door)."
  default     = ["0.0.0.0/0"]
}

variable "team_budgets_usd" {
  type        = map(number)
  description = "Monthly gateway budget per team; applied by scripts/bootstrap.py against the gateway."
  default     = { engineering = 300, finance = 150, hr = 150, sales = 200, exec = 100 }
}
