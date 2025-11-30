import jwt
import time
import requests
import os
from dotenv import load_dotenv

load_dotenv()

APP_ID = os.getenv("GITHUB_APP_ID")
PRIVATE_KEY_PATH = os.getenv("GITHUB_PRIVATE_KEY_PATH")

def load_private_key():
    """Reads the .pem file content."""
    try:
        with open(PRIVATE_KEY_PATH, 'r') as f:
            return f.read()
    except FileNotFoundError:
        print(f"Error: Could not find private key at {PRIVATE_KEY_PATH}")
        return None

def generate_jwt():
    """
    Generates a JWT (JSON Web Token) signed with your Private Key.
    This token is valid for 10 minutes.
    """
    pem_data = load_private_key()
    if not pem_data:
        return None

    now = int(time.time())
    payload = {
        "iat": now,
        "exp": now + (10 * 60),
        "iss": APP_ID
    }

    encoded_jwt = jwt.encode(payload, pem_data, algorithm="RS256")
    return encoded_jwt

def get_installation_access_token(installation_id):
    """
    Exchanges the JWT for an actionable Access Token for a specific installation.
    You need this token to actually post comments or read code.
    """
    jwt_token = generate_jwt()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Accept": "application/vnd.github.v3+json"
    }

    url = f"https://api.github.com/app/installations/{installation_id}/access_tokens"
    response = requests.post(url, headers=headers)

    if response.status_code == 201:
        return response.json()["token"]
    else:
        print(f"Failed to get access token: {response.status_code} - {response.text}")
        return None

if __name__ == "__main__":
    print("Testing Authentication...")
    
    token = generate_jwt()
    if token:
        print("JWT Generated successfully!")
        
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github.v3+json"
        }
        resp = requests.get("https://api.github.com/app/installations", headers=headers)
        
        if resp.status_code == 200:
            installations = resp.json()
            if len(installations) > 0:
                inst_id = installations[0]['id']
                user = installations[0]['account']['login']
                print(f"Connection Successful! Found installation for user: {user}")
                print(f"Installation ID: {inst_id} (You will need this automatically later)")
            else:
                print("Auth worked, but the App is not installed on any repo yet.")
                print("Go to your App settings -> 'Install App' and install it on your account.")
        else:
            print(f"Connection Failed: {resp.status_code}")