#!/usr/bin/env python3
import subprocess
import sys
import time

def run_command(cmd, description):
    print(f"\n{'='*50}")
    print(f"{description}")
    print(f"{'='*50}")
    result = subprocess.run(cmd, shell=True)
    if result.returncode != 0:
        print(f"Error: {description} failed with exit code {result.returncode}")
        sys.exit(result.returncode)
    return result

def wait_for_postgres(max_attempts=30, delay=1):
    print(f"\n{'='*50}")
    print("Waiting for PostgreSQL to be ready...")
    print(f"{'='*50}")
    for attempt in range(max_attempts):
        result = subprocess.run(
            "docker compose exec -T postgres pg_isready -U postgres",
            shell=True,
            capture_output=True
        )
        if result.returncode == 0:
            print("PostgreSQL is ready!")
            return True
        print(f"Attempt {attempt + 1}/{max_attempts}: PostgreSQL not ready yet...")
        time.sleep(delay)
    print("Error: PostgreSQL did not become ready in time")
    sys.exit(1)

def main():
    print("Starting development environment...")
    
    run_command(
        "docker compose up -d postgres",
        "Starting PostgreSQL container"
    )
    
    wait_for_postgres()
    
    run_command(
        "alembic upgrade head",
        "Running Alembic migrations"
    )
    
    run_command(
        "python manage_translations.py update-all",
        "Compiling translations for all agents"
    )
    
    print(f"\n{'='*50}")
    print("Development environment is ready!")
    print(f"{'='*50}")

if __name__ == "__main__":
    main()
