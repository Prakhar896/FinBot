# Help command
help: ## Show this help message
	@echo "FinBot Dev - Available Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install project dependencies
	pip install -r requirements.txt

dev: ## Run the application for local development
	python -m uvicorn src.main:app --host 0.0.0.0 --port 8000 --app-dir app

devr: ## Run the application with auto-reload for local development
	python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000 --app-dir app

freeze: ## Freeze the current dependencies into requirements.txt
	pip freeze > requirements.txt

build: ## Build Docker container image
	docker build . -t finbot-img

run: ## Run new Docker container from image
	docker run -d --env-file .env -p 8000:8000 --name finbot finbot-img

start: build run ## Build and run the Docker container

stop: stops ## Stop all running Docker containers
	docker rm -f finbot || true

stops: ## Soft stop the Docker container
	docker stop finbot || true

logs: ## View logs of the Docker container
	docker logs -f finbot

shell: ## Access the shell of the running Docker container
	docker exec -it finbot /bin/bash

cpdb: ## Copy container's database file to local machine
	docker cp finbot:/app/finbot.db ./container-finbot.db

rmi: ## Remove the Docker container image
	docker rmi finbot-img

rmc: ## Remove the Docker container
	docker rm finbot

genrevision: ## Generate a new database revision with alembic (usage: make genrevision MSG="your message")
	cd app && alembic revision --autogenerate -m "$(MSG)" && cd ..

restart: stop run ## Restart the Docker container

rebuild: stop build run ## Rebuild and restart the Docker container

genspec: ## Generate the OpenAPI spec file
	python openapigen.py
