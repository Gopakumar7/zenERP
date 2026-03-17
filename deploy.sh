#!/bin/bash

# ZenERP Deployment Script
# Automatically generated based on user input

set -e

echo "-------------------------------------"
echo "ZenERP Deployment Script Starting"
echo "-------------------------------------"

PROJECT_DIR=~/zenERP

cd $PROJECT_DIR

echo "Stopping existing containers..."
docker-compose down -v --remove-orphans || true

echo "Removing old docker images..."
docker image prune -af || true

echo "Pulling latest code from Git..."
git fetch origin
git reset --hard origin/main
git pull origin main

echo "Building fresh docker image..."
docker-compose build --no-cache

echo "Starting database container..."
docker-compose up -d db

echo "Waiting for database to initialize..."
sleep 15

echo "Running Django migrations..."
docker-compose run --rm -T web python src/manage.py migrate

echo "Creating admin superuser (admin/admin)..."

docker-compose run --rm -T web python src/manage.py shell <<EOF
from django.contrib.auth import get_user_model
User = get_user_model()

username = "admin"
password = "admin"
email = "admin@example.com"

if not User.objects.filter(username=username).exists():
    print("Creating admin user...")
    User.objects.create_superuser(username=username, email=email, password=password)
else:
    print("Admin user already exists. Skipping.")
EOF

echo "Running Seed test data..."
docker-compose run --rm -T web python src/seed_test_data.py

echo "Running Unit tests..."
docker-compose run --rm -T web python src/manage.py test

echo "Running end to end tests..."
docker-compose run --rm -T web python src/test_end_to_end.py

echo "Running Acceptance tests..."
docker-compose run --rm -T web python src/acceptance_tests.py

echo "Starting web container..."
docker-compose up -d web

echo "Waiting for web container..."
sleep 10

echo "-------------------------------------"
docker-compose ps
