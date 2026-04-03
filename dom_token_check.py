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
Check DNS Records (CNAME or TXT)
"""
def get_dns_record(domain, record_type, expected_content):
    try:
        answers = dns.resolver.resolve(domain, record_type)
        results = [str(rdata).strip('"') for rdata in answers]
        
        # Check for match (fuzzy match with rstrip for trailing dots)
        success = any(expected_content.rstrip('.') == r.rstrip('.') for r in results)
        status = "✅ PASS" if success else "❌ FAIL"
        detail = "Match found." if success else "No matching record found in results."

        debug(f"Running {record_type} for {domain}: {results}")
        return results, status, detail

    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        msg = f"No {record_type} record found."
        debug(msg)
        return [], "❌ FAIL", msg
    
    except Exception as e:
        msg = f"DNS lookup failed: {str(e)}"
        debug(msg)
        return [], "❌ FAIL", msg

"""
Check HTTP Content
"""
def check_http_content(url, expected_content):
    debug(f"Checking URL content: {url}")
    try:
        response = requests.get(url, timeout=(5, 10))
        
        if response.status_code == 200:
            actual = response.text
            status, detail = verify_http_content_alignment(actual, expected_content)
            return actual, status, detail
        else:
            return f"Status {response.status_code}", "❌ FAIL", f"Server returned non-200 code."

    except requests.exceptions.SSLError as e:
        return "SSL Error", "❌ FAIL", f"SSL Certificate Problem: {str(e).split(']')[-1].strip()}"
    except requests.exceptions.ConnectionError:
        return "Connection Error", "❌ FAIL", "DNS Resolution Failed or Server Unreachable."
    except Exception as e:
        return "Error", "❌ FAIL", str(e)

## Extension of HTTP File check
"""
Strict character-by-character comparison
Extension of HTTP Token check
"""
def verify_http_content_alignment(actual, expected):
    """
    Performs a strict check for case sensitivity.
    Trailing newlines or spaces are ignored via .strip().
    """
    # Clean the actual response of trailing/leading whitespace/newlines
    actual_clean = actual.strip()
    
    if actual_clean == expected:
        return "✅ PASS", "Match is perfect (ignoring trailing whitespace/newlines)."

    # Check for length differences
    if len(actual_clean) != len(expected):
        return "❌ FAIL", f"Length mismatch: Returned={len(actual_clean)}, Expected={len(expected)}."

    # Check for case sensitivity or character mismatch
    for i, (a, e) in enumerate(zip(actual_clean, expected)):
        if a != e:
            if a.lower() == e.lower():
                return "❌ FAIL", f"Case mismatch at index {i}: '{a}' should be '{e}'."
            else:
                return "❌ FAIL", f"Char mismatch at index {i}: '{a}' instead of '{e}'."

    return "❌ FAIL", "Unknown mismatch."

"""
Check HTTP Redirect
"""
def check_http_redirect(url, expected_target):
    debug(f"Checking URL redirect: {url}")
    try:
        response = requests.get(url, timeout=(5, 10), allow_redirects=False)

        if 300 <= response.status_code < 400:
            actual = response.headers.get('Location', 'No Redirect Found')
            success = actual.rstrip('.') == expected_target.rstrip('.')
            status = "✅ PASS" if success else "❌ FAIL"
            detail = "Redirect matches." if success else "Redirect location mismatch."
            return actual, status, detail
        else:
            return f"Status {response.status_code}", "❌ FAIL", "Expected 3xx redirect."

    except requests.exceptions.SSLError as e:
        return "SSL Error", "❌ FAIL", f"SSL Certificate Problem: {str(e).split(']')[-1].strip()}"
    except requests.exceptions.ConnectionError:
        return "Connection Error", "❌ FAIL", "DNS Resolution Failed or Server Unreachable."
    except Exception as e:
        return "Error", "❌ FAIL", str(e)

"""
Fetch domain validation data from Akamai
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
        actual, status, detail = get_dns_record(cname['name'], "CNAME", cname['target'])
        print(f"[DNS CNAME]")
        print(f" Verifying: {cname['name']}")
        print(f" Expected:  {cname['target']}")
        print(f" Returned:  {actual}")
        print(f" Result:    {status}")
        if status == "❌ FAIL": print(f" Reason:    {detail}")
        print()

    # TXT Check
    txt = challenge.get("txtRecord")
    if txt:
        actual, status, detail = get_dns_record(txt['name'], "TXT", txt['value'])
        print(f"[DNS TXT]")
        print(f" Verifying: {txt['name']}")
        print(f" Expected:  {txt['value']}")
        print(f" Returned:  {actual}")
        print(f" Result:    {status}")
        if status == "❌ FAIL": print(f" Reason:    {detail}")
        print()

    # HTTP File Check
    http_file = challenge.get("httpFile")
    if http_file:
        actual, status, detail = check_http_content(http_file['path'], http_file['content'])
        print(f"[HTTP Token]")
        print(f" Verifying: {http_file['path']}")
        print(f" Expected:  {http_file['content']}")
        print(f" Returned:  {repr(actual)}")
        print(f" Result:    {status}")
        if status == "❌ FAIL": print(f" Reason:    {detail}")
        print()

    # Redirect Check
    redir = challenge.get("httpRedirect")
    if redir:
        actual, status, detail = check_http_redirect(redir['from'], redir['to'])
        print(f"[HTTP Redirect]")
        print(f" Verifying: {redir['from']}")
        print(f" Expected:  {redir['to']}")
        print(f" Returned:  {actual}")
        print(f" Result:    {status}")
        if status == "❌ FAIL": print(f" Reason:    {detail}")
        print()

"""
MAIN
"""
def main():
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

    if status == "VALIDATED":
        print(f"✅ {name} ({scope}) was validated by {method} on {v_date}")
        return

    if status in ["REQUEST_ACCEPTED", "VALIDATION_IN_PROGRESS"]:
        challenge = validation_data.get("validationChallenge", {})
        print(f"--- Current DOM validation status: {status} for {name} ---\n")
        evaluate_challenge(challenge)
    else:
        print(f"Unknown Domain Status: {status}")

if __name__ == "__main__":
    main()