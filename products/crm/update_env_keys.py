#!/usr/bin/env python3
"""
Script to update security keys in .env file
This helps ensure security keys are properly set after pulling latest code
"""

import os
import secrets
from pathlib import Path

def update_env_file():
    env_file = Path('.env')
    
    if not env_file.exists():
        print("ERROR: .env file not found. Please create it from .env.example first.")
        return False
    
    # Read current content
    with open(env_file, 'r') as f:
        content = f.read()
    
    # Generate new keys if they're placeholders or missing
    new_secret_key = secrets.token_urlsafe(32)
    new_jwt_secret_key = secrets.token_urlsafe(32)
    
    updated = False
    
    # Check and update SECRET_KEY
    if 'SECRET_KEY=replace_with_a_random_secret' in content or 'SECRET_KEY=' not in content:
        content = content.replace('SECRET_KEY=replace_with_a_random_secret', f'SECRET_KEY={new_secret_key}')
        if 'SECRET_KEY=' not in content:
            content += f'\nSECRET_KEY={new_secret_key}'
        updated = True
        print(f"[+] Updated SECRET_KEY")
    else:
        print("[+] SECRET_KEY already configured")
    
    # Check and update JWT_SECRET_KEY
    if 'JWT_SECRET_KEY=replace_with_a_different_random_secret' in content or 'JWT_SECRET_KEY=' not in content:
        content = content.replace('JWT_SECRET_KEY=replace_with_a_different_random_secret', f'JWT_SECRET_KEY={new_jwt_secret_key}')
        if 'JWT_SECRET_KEY=' not in content:
            content += f'\nJWT_SECRET_KEY={new_jwt_secret_key}'
        updated = True
        print(f"[+] Updated JWT_SECRET_KEY")
    else:
        print("[+] JWT_SECRET_KEY already configured")
    
    if updated:
        # Write updated content
        with open(env_file, 'w') as f:
            f.write(content)
        print("\n[SUCCESS] Security keys updated successfully in .env file")
        print("\nGenerated keys:")
        print(f"  SECRET_KEY: {new_secret_key}")
        print(f"  JWT_SECRET_KEY: {new_jwt_secret_key}")
        return True
    else:
        print("\n[SUCCESS] All security keys already properly configured")
        return False

if __name__ == "__main__":
    print("CRM Security Key Configuration")
    print("=" * 40)
    print()
    
    update_env_file()