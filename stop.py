#!/usr/bin/env python3
import subprocess
import sys

def run_command(cmd, description):
    print(f"\n{'='*50}")
    print(f"{description}")
    print(f"{'='*50}")
    result = subprocess.run(cmd, shell=True)
    if result.returncode != 0:
        print(f"Error: {description} failed with exit code {result.returncode}")
        sys.exit(result.returncode)
    return result

def main():
    print("Stopping development environment...")
    
    run_command(
        "docker compose down -v",
        "Stopping containers and removing volumes"
    )
    
    print(f"\n{'='*50}")
    print("Development environment stopped!")
    print(f"{'='*50}")

if __name__ == "__main__":
    main()
