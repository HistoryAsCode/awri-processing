# AWRI Processing Makefile
# Provides convenient commands for development and deployment

.PHONY: help
help: ## Show this help message
	@echo "AWRI Processing - Development Commands"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# Environment setup
.PHONY: setup
setup: ## Initial project setup
	@echo "Setting up AWRI Processing environment..."
	chmod +x setup.sh
	./setup.sh
	@echo "Setup complete! Copy .env.example to .env and configure."

.PHONY: install
install: ## Install Python dependencies
	pip install --upgrade pip
	pip install -r requirements.txt
	pip install -e .

.PHONY: install-dev
install-dev: install ## Install development dependencies
	pip install -r requirements-dev.txt
	pre-commit install

# Docker commands
.PHONY: build
build: ## Build Docker images
	docker-compose build

.PHONY: up
up: ## Start all services
	docker-compose up -d

.PHONY: down
down: ## Stop all services
	docker-compose down

.PHONY: restart
restart: down up ## Restart all services

.PHONY: logs
logs: ## Show logs from all services
	docker-compose logs -f

.PHONY: logs-db
logs-db: ## Show database logs
	docker-compose logs -f postgres

.PHONY: logs-worker
logs-worker: ## Show worker logs
	docker-compose logs -f processor

.PHONY: ps
ps: ## Show running containers
	docker-compose ps

# Database commands
.PHONY: db-create
db-create: ## Create database
	docker exec awri-postgres createdb -U postgres awri_processing 2>/dev/null || true
	docker exec awri-postgres psql -U postgres -d awri_processing -f /docker-entrypoint-initdb.d/01-init.sql

.PHONY: db-migrate
db-migrate: ## Run database migrations
	docker exec awri-processor alembic upgrade head

.PHONY: db-rollback
db-rollback: ## Rollback last migration
	docker exec awri-processor alembic downgrade -1

.PHONY: db-reset
db-reset: ## Reset database (WARNING: destroys all data)
	@echo "WARNING: This will destroy all data. Press Ctrl+C to cancel, or Enter to continue."
	@read confirm
	docker exec awri-postgres dropdb -U postgres awri_processing 2>/dev/null || true
	docker exec awri-postgres createdb -U postgres awri_processing
	docker exec awri-postgres psql -U postgres -d awri_processing -f /docker-entrypoint-initdb.d/01-init.sql
	docker exec awri-processor alembic upgrade head 2>/dev/null || true

.PHONY: db-backup
db-backup: ## Backup database
	@mkdir -p backups
	docker exec awri-postgres pg_dump -U postgres awri_processing | gzip > backups/awri_processing_$$(date +%Y%m%d_%H%M%S).sql.gz
	@echo "Database backed up to backups/"

.PHONY: db-shell
db-shell: ## Open PostgreSQL shell
	docker exec -it awri-postgres psql -U postgres -d awri_processing

# Worker commands
.PHONY: worker
worker: ## Start Celery worker
	celery -A ingestion.celery_config worker --loglevel=info

.PHONY: worker-beat
worker-beat: ## Start Celery beat scheduler
	celery -A ingestion.celery_config beat --loglevel=info

.PHONY: worker-flower
worker-flower: ## Start Flower monitoring
	celery -A ingestion.celery_config flower

# Testing commands
.PHONY: test
test: ## Run tests
	pytest

.PHONY: test-coverage
test-coverage: ## Run tests with coverage
	pytest --cov=. --cov-report=html --cov-report=term

.PHONY: test-watch
test-watch: ## Run tests in watch mode
	ptw

# Code quality
.PHONY: lint
lint: ## Run linters
	flake8 .
	mypy .

.PHONY: format
format: ## Format code with black
	black .
	isort .

.PHONY: check
check: ## Check code quality
	black --check .
	isort --check .
	flake8 .
	mypy .

# Development server
.PHONY: dev
dev: ## Start development server
	FLASK_ENV=development FLASK_DEBUG=1 flask run

.PHONY: dev-all
dev-all: ## Start all development services
	@echo "Starting all development services..."
	@make up
	@sleep 5
	@make worker &
	@make worker-beat &
	@make dev

# Cleaning
.PHONY: clean
clean: ## Clean temporary files
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "*.egg" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name ".coverage" -delete

.PHONY: clean-logs
clean-logs: ## Clean log files
	rm -f logs/*.log
	rm -f logs/*.json

.PHONY: clean-data
clean-data: ## Clean data files (WARNING: removes processed data)
	@echo "WARNING: This will remove processed data. Press Ctrl+C to cancel, or Enter to continue."
	@read confirm
	rm -rf data/processed/*
	rm -rf data/staging/*

# Monitoring
.PHONY: monitor
monitor: ## Open monitoring dashboard
	@echo "Opening monitoring dashboards..."
	@echo "PgAdmin: http://localhost:5050"
	@echo "Flower: http://localhost:5555"
	@echo "Validation UI: http://localhost:5000"

# Documentation
.PHONY: docs
docs: ## Build documentation
	cd docs && sphinx-build -b html . _build/html

.PHONY: docs-serve
docs-serve: docs ## Serve documentation
	cd docs/_build/html && python -m http.server 8080

# Deployment
.PHONY: deploy-staging
deploy-staging: ## Deploy to staging
	@echo "Deploying to staging..."
	# Add staging deployment commands

.PHONY: deploy-production
deploy-production: ## Deploy to production
	@echo "WARNING: Deploying to production. Press Ctrl+C to cancel, or Enter to continue."
	@read confirm
	# Add production deployment commands

# Utilities
.PHONY: shell
shell: ## Open Python shell with app context
	python -c "from config.settings import settings; import IPython; IPython.embed()"

.PHONY: generate-secret
generate-secret: ## Generate a secret key
	@python -c "import secrets; print(secrets.token_urlsafe(32))"

.PHONY: check-env
check-env: ## Check environment configuration
	@python -c "from config.settings import settings, validate_settings; validate_settings(); print('Configuration OK')"

.PHONY: stats
stats: ## Show project statistics
	@echo "Project Statistics:"
	@echo "==================="
	@echo "Python files: $$(find . -name '*.py' | wc -l)"
	@echo "Lines of code: $$(find . -name '*.py' -exec wc -l {} + | tail -1)"
	@echo "Test files: $$(find . -name 'test_*.py' | wc -l)"
	@echo ""
	@echo "Docker containers:"
	@docker-compose ps

# Default target
.DEFAULT_GOAL := help