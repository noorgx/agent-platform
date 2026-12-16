---
title: Platform architecture overview
groups: [engineering]
owner: Platform team
---
# Platform architecture overview

The shipment platform is 6 services on Azure Container Apps: booking, tracking, pricing, routing, notifications and billing.

Services talk through Azure Service Bus topics; booking events fan out to tracking and billing. The main database is Azure Database for PostgreSQL with one schema per service.

The routing service calls an external maps API and caches routes in Redis for 6 hours.

Observability: OpenTelemetry to Azure Monitor; dashboards in Grafana; alerts page on-call through PagerDuty.
