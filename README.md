# Uptime Monitor

A lightweight full-stack uptime monitor that periodically pings registered URLs and displays their operational status and response times.

---

## System Verification

### 1-Line Setup

Launch the entire ecosystem (PostgreSQL, backend API, frontend dashboard) with:

```bash
docker compose up --build
```

| Service   | URL                        |
|-----------|----------------------------|
| Dashboard | http://localhost:3000      |
| API       | http://localhost:8000      |

> **Prerequisite:** [Docker Desktop](https://docs.docker.com/desktop/setup/install/mac-install/) must be installed and running.

---

### Testing Steps

Use these exact steps to verify that the monitor correctly detects **Up** and **Down** states.

#### Step 1 — Start the stack

```bash
docker compose up --build
```

Wait until you see log lines from all three services: `db`, `backend`, and `frontend`.

#### Step 2 — Add a healthy URL (`https://example.com`)

**Via the dashboard:**

1. Open http://localhost:3000
2. Enter `https://example.com` in the **Add URL** field
3. Click **Monitor URL**

**Expected result:**

| Column         | Value              |
|----------------|--------------------|
| Status         | **Up** (green)     |
| HTTP Code      | `200`              |
| Response Time  | e.g. `150 ms`      |
| Last Checked   | current timestamp  |

**Via the API (optional cross-check):**

```bash
curl -s -X POST http://localhost:8000/urls \
  -H "Content-Type: application/json" \
  -d '{"url": "https://example.com"}' | python3 -m json.tool
```

Look for `"is_up": true` and `"status_code": 200` in the response.

#### Step 3 — Add an unreachable URL

**Via the dashboard:**

1. Enter `http://invalid.localhost.test` in the **Add URL** field
2. Click **Monitor URL**

**Expected result:**

| Column         | Value                          |
|----------------|--------------------------------|
| Status         | **Down** (red)                 |
| HTTP Code      | `—` (DNS/connection failure)   |
| Response Time  | elapsed ms until failure       |
| Last Checked   | current timestamp              |

**Via the API (alternative broken target):**

```bash
curl -s -X POST http://localhost:8000/urls \
  -H "Content-Type: application/json" \
  -d '{"url": "http://127.0.0.1:59999"}' | python3 -m json.tool
```

Look for `"is_up": false` and `"status_code": null`.

#### Step 4 — Confirm live updates

Leave the dashboard open for ~60 seconds. The **Last Checked** column should refresh as the background scheduler re-pings each URL every minute. The dashboard itself polls the API every 5 seconds.

#### Step 5 — Clean up

```bash
docker compose down        # stop containers
docker compose down -v     # stop containers + delete database volume
```

---

### Deployment Sketch

For this MVP scale (a few dozen URLs, checks every ~60 seconds), a simple single-region AWS topology is sufficient. The health-check scheduler runs inside the backend process — no separate worker service is needed.

```
                    ┌─────────────────────────────────────────┐
                    │              AWS (us-east-1)              │
                    │                                         │
  Users ──HTTPS──►  │  CloudFront ──► S3 (React static build) │
                    │                                         │
                    │  Route 53 ──► ALB ──► ECS Fargate       │
                    │              (backend, 1 task)          │
                    │                    │                    │
                    │                    ▼                    │
                    │              RDS PostgreSQL             │
                    │              (db.t4g.micro)             │
                    └─────────────────────────────────────────┘
                              │
                              │ outbound HTTP GET (health checks)
                              ▼
                        Monitored URLs
```

| Component  | Service                          | Notes                                      |
|------------|----------------------------------|--------------------------------------------|
| Frontend   | S3 + CloudFront                  | Built React assets; `VITE_API_URL` → ALB   |
| Backend    | ECS Fargate (1 task) + ALB       | Runs FastAPI + 60s health-check loop       |
| Database   | RDS PostgreSQL (db.t4g.micro)    | Stores URLs and check history              |
| Secrets    | AWS Secrets Manager              | `DATABASE_URL` injected into ECS task      |
| DNS / TLS  | Route 53 + ACM                   | Certificate on the ALB                     |

Hypothetical Terraform snippet:

```hcl
resource "aws_db_instance" "uptime" {
  identifier        = "uptime-monitor"
  engine            = "postgres"
  engine_version    = "16"
  instance_class    = "db.t4g.micro"
  allocated_storage = 20
  db_name           = "uptime"
  username          = var.db_username
  password          = var.db_password
  skip_final_snapshot = true
}

resource "aws_ecs_task_definition" "backend" {
  family                   = "uptime-backend"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512

  container_definitions = jsonencode([{
    name  = "backend"
    image = "${var.ecr_repo_url}:latest"
    portMappings = [{ containerPort = 8000 }]
    environment = [
      { name = "CHECK_INTERVAL_SECONDS", value = "60" }
    ]
    secrets = [{
      name      = "DATABASE_URL"
      valueFrom = aws_secretsmanager_secret.db_url.arn
    }]
  }])
}

resource "aws_ecs_service" "backend" {
  name            = "uptime-backend"
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.backend.arn
  desired_count   = 1
  launch_type     = "FARGATE"

  load_balancer {
    target_group_arn = aws_lb_target_group.backend.arn
    container_name   = "backend"
    container_port   = 8000
  }
}

resource "aws_s3_bucket" "frontend" {
  bucket = "${var.project_name}-frontend"
}

# CloudFront distribution + ACM cert + Route 53 record (omitted for brevity)
```

At higher scale, I would split the checker into a dedicated worker (second ECS service or Lambda on a schedule) and add check-history retention policies.

---

## Architecture (Local)

```
┌─────────────┐     HTTP      ┌─────────────┐     SQL       ┌────────────┐
│   Frontend  │ ────────────► │   Backend   │ ────────────► │ PostgreSQL │
│  (React)    │ ◄──────────── │  (FastAPI)  │               │            │
└─────────────┘               └──────┬──────┘               └────────────┘
                                     │
                                     │ HTTP GET (every 60s)
                                     ▼
                              Monitored URLs
```

- **Backend** (`/backend`): FastAPI service — registers URLs, pings every 60s, stores status code, response time, and timestamp.
- **Frontend** (`/frontend`): React dashboard — lists URLs with up/down badges, refreshes every 5s.
- **Database**: PostgreSQL — stores monitored URLs and health-check history.

## API Endpoints

| Method | Path            | Description                                  |
|--------|-----------------|----------------------------------------------|
| GET    | `/health`       | Service health probe                         |
| GET    | `/urls`         | List all monitored URLs with latest check    |
| POST   | `/urls`         | Register a URL (`{"url": "https://..."}`)   |
| DELETE | `/urls/{id}`    | Stop monitoring a URL                        |

## AI Collaboration

See [AI_LOG.md](./AI_LOG.md) for details on how AI tools were used to build this project.
