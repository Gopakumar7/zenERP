import requests
import sys

# Constants
BASE_URL = "http://localhost:8000"
LOGIN_URL = f"{BASE_URL}/admin/login/"
DASHBOARD_URL = f"{BASE_URL}/dashboard/"
USERNAME = "admin"
PASSWORD = "admin"

def verify_dashboard():
    session = requests.Session()
    
    # 1. Get Login Page to get CSRF token
    try:
        r = session.get(LOGIN_URL)
        r.raise_for_status()
    except Exception as e:
        print(f"Failed to access login page: {e}")
        return

    csrf_token = session.cookies.get('csrftoken')
    if not csrf_token:
        print("Could not get CSRF token")
        return

    # 2. Login
    login_data = {
        'username': USERNAME,
        'password': PASSWORD,
        'csrfmiddlewaretoken': csrf_token,
        'next': '/dashboard/'
    }
    
    r = session.post(LOGIN_URL, data=login_data, headers={'Referer': LOGIN_URL})
    
    if r.url == LOGIN_URL:
        print("Login failed. Still on login page.")
        return
    
    print(f"Logged in. Current URL: {r.url}")
    
    # 3. Get Dashboard
    r = session.get(DASHBOARD_URL)
    content = r.text
    
    # 4. Check for literal tags using Regex (to catch multi-line)
    import re
    # Match {{ followed by anything until }}
    literal_tags = re.findall(r'\{\{.*?\}\}', content, re.DOTALL)
    
    # Filter out valid JS objects if any (unlikely in this context but possible)
    # We are looking for Django tags like {{ variable }}
    
    found_issues = []
    for tag in literal_tags:
        # Ignore empty/whitespace only tags if any
        if not tag.strip('{} \n\r\t'):
            continue
        # Ignore JS objects in script tags? 
        # But we are looking for kpi_revenue specifically
        if 'kpi_' in tag or 'company_config' in tag:
            found_issues.append(tag)

    if found_issues:
        print("FAIL: Found literal template tags in response:")
        for issue in found_issues:
            print(f"  - {repr(issue)}")
            
        # Print snippet around the first issue
        idx = content.find(found_issues[0])
        start = max(0, idx - 100)
        end = min(len(content), idx + 100)
        print("\nSnippet:")
        print(content[start:end])
    else:
        print("PASS: No literal template tags found in response.")

if __name__ == "__main__":
    verify_dashboard()
