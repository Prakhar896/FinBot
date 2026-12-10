# Help command
help: ## Show this help message
	@echo "FinBot UI - Available Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies
	npm install

dev: ## Run development server
	npm run dev

start: install dev ## Install dependencies and start dev server

build: ## Build the project
	npm run build

genspec: ## Generate API client from OpenAPI spec
	curl http://localhost:8000/api/openapi.json -o openapi.json
	npm run generate:api
