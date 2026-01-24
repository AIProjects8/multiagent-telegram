#!/usr/bin/env python3
import subprocess
import sys

def main():
    print("Restarting development environment...")
    
    result = subprocess.run([sys.executable, "dev_stop.py"])
    if result.returncode != 0:
        print("Error: dev_stop.py failed")
        sys.exit(result.returncode)
    
    result = subprocess.run([sys.executable, "dev_start.py"])
    if result.returncode != 0:
        print("Error: dev_start.py failed")
        sys.exit(result.returncode)

if __name__ == "__main__":
    main()
