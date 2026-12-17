.PHONY: help up down logs

help:
	@echo "make up    - start the stack"
	@echo "make down  - stop the stack"
	@echo "make logs  - follow logs"

up:
	docker compose -f deploy/compose/docker-compose.yml up -d --build

down:
	docker compose -f deploy/compose/docker-compose.yml down -v

logs:
	docker compose -f deploy/compose/docker-compose.yml logs -f
