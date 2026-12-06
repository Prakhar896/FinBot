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
