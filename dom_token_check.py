import argparse
import sys
import requests
import json
import dns.resolver
from akamai.edgegrid import EdgeGridAuth, EdgeRc

# Initial state
DEBUG = False

"""
Debug Mode
"""
def debug(msg: str):
    """Prints debug messages if the global DEBUG flag is True."""
    if DEBUG:
        print(f"[DEBUG] {msg}")


"""
Parsing argument
"""
def parse_args():
    parser = argparse.ArgumentParser(description="Akamai Domain Validation Comparison Tool")
    parser.add_argument("hostname", help="The target domain/hostname")
    parser.add_argument("-s", "--scope", required=True, type=str.upper, 
                        choices=["HOST", "DOMAIN", "WILDCARD"], help="Validation scope")
    parser.add_argument("--debug", action="store_true", help="Enable debug output")
    return parser.parse_args()

"""
Check challenges and token
"""
# DNS Checks (CNAME and TXT)
def get_dns_record(domain, record_type):
    try:
        # Using the default resolver avoids the 'blank slate' timeout issue
        answers = dns.resolver.resolve(domain, record_type)
        results = [str(rdata).strip('"') for rdata in answers]
        
        debug(f"Running {record_type} for {domain}: {results}")
        return results
    
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        debug(f"No {record_type} record found for {domain}")
        return []
    
    except Exception as e:
        debug(f"DNS lookup failed for {domain} ({record_type}): {e}")
        return []

# Check HTTP Content
def check_http_content(url, expected_content):
    debug(f"Checking URL content: {url}")

    try:
        # We set a shorter timeout for the connection phase to catch missing DNS quickly
        response = requests.get(url, timeout=(5, 10)) 
        actual = response.text.strip()
        status = "✅ PASS" if actual == expected_content.strip() else "❌ FAIL"
        
        return actual, status
    
    except requests.exceptions.ConnectionError:
        # This triggers if DNS fails or the server is down
        error_msg = "DNS Resolution Failed / Server Unreachable"
        return error_msg, "❌ FAIL"
        
    except Exception as e:
        return f"Error: {str(e)}", "❌ FAIL"


# Check HTTP Redirect
def check_http_redirect(url, expected_target):
    debug(f"Checking URL redirect: {url}")

    try:
        response = requests.get(url, timeout=(5, 10), allow_redirects=False)
        actual = response.headers.get('Location', 'No Redirect Found')
        
        status = "✅ PASS" if actual.rstrip('.') == expected_target.rstrip('.') else "❌ FAIL"

        return actual, status

    except requests.exceptions.ConnectionError:
        # This triggers if DNS fails or the server is down
        error_msg = "DNS Resolution Failed / Server Unreachable"
        return error_msg, "❌ FAIL"

    except Exception as e:
        return f"Error: {str(e)}", "❌ FAIL"

"""
Running /domain-validation/v1/domains/{domain}
"""
def get_domain_validation(domain, scope):
    try:
        edgerc = EdgeRc('~/.edgerc')
        section = 'default'
        baseurl = edgerc.get(section, 'host')
        account_id = edgerc.get(section, 'account_key')
        
        session = requests.Session()
        session.auth = EdgeGridAuth.from_edgerc(edgerc, section)
        
        if not baseurl.startswith('https://'):
            baseurl = f"https://{baseurl}"
            
        endpoint = f"{baseurl}/domain-validation/v1/domains/{domain}"
        qs = {'accountSwitchKey': account_id, 'validationScope': scope}
        
        response = session.get(endpoint, params=qs)
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"--- API ERROR ---")
            print(f"Status Code: {response.status_code}")
            print(f"Response Body: {response.text}")
            if response.status_code == 404:
                print(f"Check that domain ({domain}) is in account {account_id}")
            return None
    except Exception as e:
        print(f"Critical Connection Error: {e}")
        return None


"""
Compare result from API and customer set up
"""
def evaluate_challenge(challenge):
    if not challenge:
        print("No challenge data found.")
        return

    # CNAME Check
    cname = challenge.get("cnameRecord")
    if cname:
        actual = get_dns_record(cname['name'], "CNAME")
        is_pass = any(cname['target'].rstrip('.') == r.rstrip('.') for r in actual)
        result = "✅ PASS" if is_pass else "❌ FAIL"
        print(f"[CNAME]\n Verifying:      {cname['name']}\n Expected CNAME: {cname['target']}\n Actual:         {actual}\n Result:         {result}\n")

    # TXT Check
    txt = challenge.get("txtRecord")
    if txt:
        actual = get_dns_record(txt['name'], "TXT")
        result = "✅ PASS" if any(txt['value'] in r for r in actual) else "❌ FAIL"
        print(f"[TXT]\n Verifying:       {txt['name']}\n Expected record: {txt['value']}\n Actual:          {actual}\n Result:          {result}\n")

    # HTTP File Check
    http_file = challenge.get("httpFile")
    if http_file:
        actual, result = check_http_content(http_file['path'], http_file['content'])
        print(f"[HTTP Token]\n Verifying: {http_file['path']}\n Expected:  {http_file['content']}\n Actual:    {actual}\n Result:    {result}\n")

    # Redirect Check
    redir = challenge.get("httpRedirect")
    if redir:
        actual, result = check_http_redirect(redir['from'], redir['to'])
        print(f"[REDIR]\n Verifying: {redir['from']}\n Expected:  {redir['to']}\n Actual:    {actual} \n Result:    {result}\n")

"""
MAIN
"""
def main():
    # Use global to ensure the entire script sees the updated DEBUG flag
    global DEBUG
    
    args = parse_args()
    DEBUG = args.debug

    validation_data = get_domain_validation(args.hostname, args.scope)
    if not validation_data:
        sys.exit(1)

    name = validation_data.get("domainName")
    scope = validation_data.get("validationScope")
    status = validation_data.get("domainStatus")
    method = validation_data.get("validationMethod", "unknown")
    v_date = validation_data.get("validationRequestedDate", "Not validated")

    debug(f"Processing Domain: {name}")

    if status == "VALIDATED":
        print(f"✅ {name} ({scope}) was validated by {method} on {v_date}")
        return

    if status in ["REQUEST_ACCEPTED", "VALIDATION_IN_PROGRESS"]:
        challenge = validation_data.get("validationChallenge", {})
        print(f"\n--- Current DOM validation status: {status} for {name} ---\n")
        evaluate_challenge(challenge)
    else:
        print(f"Unknown Domain Status: {status}")

if __name__ == "__main__":
    main()