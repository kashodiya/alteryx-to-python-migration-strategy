

#!/usr/bin/env python3
"""
Setup script for Alteryx Migration System

This script helps set up the environment and dependencies for the migration system.
"""

import subprocess
import sys
import os
from pathlib import Path


def check_python_version():
    """Check if Python version is compatible"""
    if sys.version_info < (3, 8):
        print("❌ Error: Python 3.8 or higher is required")
        print(f"Current version: {sys.version}")
        return False
    print(f"✅ Python version: {sys.version.split()[0]}")
    return True


def install_requirements():
    """Install required packages from requirements.txt"""
    requirements_file = Path("requirements.txt")
    
    if not requirements_file.exists():
        print("❌ Error: requirements.txt not found")
        return False
    
    try:
        print("📦 Installing dependencies from requirements.txt...")
        subprocess.check_call([
            sys.executable, "-m", "pip", "install", "-r", "requirements.txt"
        ])
        print("✅ Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error installing dependencies: {e}")
        return False


def verify_installation():
    """Verify that key packages are installed correctly"""
    required_packages = [
        'pandas',
        'numpy', 
        'requests',
        'openpyxl'
    ]
    
    print("🔍 Verifying installation...")
    
    for package in required_packages:
        try:
            __import__(package)
            print(f"✅ {package}")
        except ImportError:
            print(f"❌ {package} - not found")
            return False
    
    return True


def run_demo():
    """Ask user if they want to run the demonstration"""
    response = input("\n🚀 Would you like to run the demonstration? (y/n): ").lower().strip()
    
    if response in ['y', 'yes']:
        try:
            print("\n" + "="*60)
            print("Running Alteryx Migration System Demo...")
            print("="*60)
            subprocess.check_call([sys.executable, "demo_migration.py"])
        except subprocess.CalledProcessError as e:
            print(f"❌ Error running demo: {e}")
        except FileNotFoundError:
            print("❌ Error: demo_migration.py not found")
    else:
        print("Demo skipped. You can run it later with: python demo_migration.py")


def main():
    """Main setup function"""
    print("🎯 Alteryx Migration System Setup")
    print("=" * 50)
    
    # Check Python version
    if not check_python_version():
        sys.exit(1)
    
    # Install requirements
    if not install_requirements():
        sys.exit(1)
    
    # Verify installation
    if not verify_installation():
        print("❌ Installation verification failed")
        sys.exit(1)
    
    print("\n✅ Setup completed successfully!")
    print("\n📚 Next steps:")
    print("1. Review the README.md for detailed usage instructions")
    print("2. Check out MIGRATION_SUMMARY.md for implementation guidance")
    print("3. Place your .yxmd files in a directory for migration")
    print("4. Run: python demo_migration.py to see examples")
    
    # Offer to run demo
    run_demo()
    
    print(f"\n🎉 Ready to migrate from Alteryx to Python!")


if __name__ == "__main__":
    main()


