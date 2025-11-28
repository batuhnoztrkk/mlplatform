migrate:	
	docker compose exec app-mlplatform python manage.py makemigrations
	docker compose exec app-mlplatform python manage.py migrate

staticfile:	
	docker compose exec app-mlplatform python manage.py collectstatic --no-input

build:
	docker-compose up --build -d