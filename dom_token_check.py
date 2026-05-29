import argparse
import sys
import requests
import json
import os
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
    """Defines and parses command line arguments, including .edgerc existence checks."""
    parser = argparse.ArgumentParser(description="Akamai Domain Ownership Manager check")
    parser.add_argument("hostname", help="The target domain/hostname")
    parser.add_argument("-s", "--scope", required=True, type=str.upper, 
                        choices=["HOST", "DOMAIN", "WILDCARD"], help="Validation scope")
    
    # Optional .edgerc overrides
    parser.add_argument("-e", "--edgerc", default="~/.edgerc", help="Path to .edgerc file (default: ~/.edgerc)")
    parser.add_argument("--section", default="default", help="Section in .edgerc file (default: default)")
    
    # Optional Account ID override
    parser.add_argument("-a", "--account", help="Account Switch Key (overrides .edgerc account_key)")
    
    parser.add_argument("--debug", action="store_true", help="Enable debug output")
    
    args = parser.parse_args()

    # Expand the tilde (~) if present in the path
    args.edgerc = os.path.expanduser(args.edgerc)

    # Check if the file exists before proceeding
    if not os.path.exists(args.edgerc):
        print(f"❌ Error: The .edgerc file was not found at: {args.edgerc}")
        sys.exit(1)

    return args


"""
Check DNS Records (CNAME or TXT)
"""
def get_dns_record(domain, record_type, expected_content):
    """
    Performs DNS lookup. For TXT, if multiple records exist and none match, 
    it reports all mismatches for the first record.
    """
    try:
        res = dns.resolver.get_default_resolver()
        answers = res.resolve(domain, record_type)
        results = [str(rdata).strip('"') for rdata in answers]
        
        exp_node = expected_content.rstrip('.')
        
        # Check if ANY record is a perfect match
        if any(exp_node == r.rstrip('.') for r in results):
            return results, "✅ PASS", "Match found."

        # If we have records but none matched, diagnose the first one found
        if results:
            # Differentiate between a completely wrong record and a 'close' one
            actual_to_compare = results[0].rstrip('.')
            _, detail = compare_content(actual_to_compare, exp_node)
            return results, "❌ FAIL", f"Records do not match:{detail}"
        
        return [], "❌ FAIL", "No records returned from DNS."

    # Handle various DNS-leve errors
    except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer):
        return [], "❌ FAIL", f"No {record_type} record found."
    except dns.exception.Timeout:
        return [], "❌ FAIL", "DNS Timeout: Resolver timed out."
    except Exception as e:
        return [], "❌ FAIL", f"DNS lookup failed: {str(e)}"


"""
Check HTTP Content
"""
def check_http_content(url, expected_content):
    """
    Fetches HTTP content and initiates strict character verification.
    Differentiates between DNS, Connection, and Timeout errors.
    """
    debug(f"Checking URL content: {url}")
    try:
        # timeout=(connect_timeout, read_timeout)
        response = requests.get(url, timeout=(5, 10))
        
        if response.status_code == 200:
            actual = response.text
            status, detail = compare_content(actual, expected_content)
            return actual, status, detail
        else:
            return f"Status {response.status_code}", "❌ FAIL", f"Server returned {response.status_code}."

    except requests.exceptions.ConnectTimeout:
        # The DNS resolved, but we couldn't establish a TCP connection
        return "Connect Timeout", "❌ FAIL", "Server did not respond (TCP Handshake failed)."

    except requests.exceptions.ReadTimeout:
        # Connected, but the server took too long to send data
        return "Read Timeout", "❌ FAIL", "Server connected but timed out during data transfer."

    except requests.exceptions.SSLError as e:
        return "SSL Error", "❌ FAIL", f"SSL Certificate Problem: {str(e).split(']')[-1].strip()}"
    
    except requests.exceptions.ConnectionError as e:
        # We check the underlying error string for 'Name or service not known' or 'gaierror'
        err_str = str(e).lower()
        if "name" in err_str or "resolve" in err_str or "getaddrinfo" in err_str:
            return "DNS Error", "❌ FAIL", "DNS Resolution Failed (Hostname does not exist)."
        
        return "Connection Error", "❌ FAIL", "Connection Refused or Network Unreachable."
    
    except Exception as e:
        return "Error", "❌ FAIL", str(e)
    

# Strict character-by-character comparison
# Extension of HTTP Token check
def compare_content(actual, expected):
    """
    Performs a strict check and returns a formatted multi-line string 
    of all mismatches found with ANSI color highlighting.
    """
    # ANSI Color Codes
    RED = "\033[1;31m"
    GREEN = "\033[1;32m"
    RESET = "\033[0m"

    actual_clean = actual.rstrip('\n')
    errors = []

    if actual_clean == expected:
        return "✅ PASS", "Match is perfect (ignoring trailing newline)."

    # 1. Length Check
    if len(actual_clean) != len(expected):
        msg = f"Length mismatch: Returned={len(actual_clean)}, Expected={len(expected)}."
        if '\r' in actual_clean and '\r' not in expected:
            msg += f" ({RED}Detected unexpected carriage return \\r{RESET})"
        errors.append(msg)

    # 2. Detailed Character Check
    for i in range(min(len(actual_clean), len(expected))):
        a, e = actual_clean[i], expected[i]
        if a != e:
            # Format the characters for display (handling hidden chars)
            char_a = repr(a) if a in ['\r', '\t', ' '] else f"'{a}'"
            char_e = f"'{e}'"
            
            if a.lower() == e.lower():
                errors.append(f"Case mismatch at index {i}: {RED}{char_a}{RESET} should be {GREEN}{char_e}{RESET}")
            else:
                errors.append(f"Char mismatch at index {i}: {RED}{char_a}{RESET} instead of {GREEN}{char_e}{RESET}")

    if errors:
        spacer = "\n             " 
        detail = spacer + spacer.join(errors)
    else:
        detail = "Unknown mismatch (check hidden characters)."

    return "❌ FAIL", detail


"""
Check HTTP Redirect
"""
def check_http_redirect(url, expected_target):
    """
    Checks for a 3xx redirect and compares Location header to target.
    Differentiates between DNS, Connection, and Timeout errors.
    """
    debug(f"Checking URL redirect: {url}")
    try:
        # Use tuple timeout to catch connection hangs early
        response = requests.get(url, timeout=(5, 10), allow_redirects=False)

        if 300 <= response.status_code < 400:
            actual = response.headers.get('Location', 'No Redirect Found')
            # Standardizing both for trailing dots
            success = actual.rstrip('.') == expected_target.rstrip('.')
            status = "✅ PASS" if success else "❌ FAIL"
            detail = "Redirect matches." if success else "Redirect location mismatch."
            return actual, status, detail
        else:
            return f"Status {response.status_code}", "❌ FAIL", f"Expected 3xx redirect but got {response.status_code}."

    except requests.exceptions.ConnectTimeout:
        # DNS resolved, but server didn't respond to the connection request
        return "Connect Timeout", "❌ FAIL", "Server did not respond (TCP Handshake failed)."

    except requests.exceptions.ReadTimeout:
        # Connection made, but server hung before sending headers
        return "Read Timeout", "❌ FAIL", "Server connected but timed out while sending headers."

    except requests.exceptions.SSLError as e:
        return "SSL Error", "❌ FAIL", f"SSL Certificate Problem: {str(e).split(']')[-1].strip()}"
    
    except requests.exceptions.ConnectionError as e:
        # Logic to identify DNS resolution failures specifically
        err_str = str(e).lower()
        if any(keyword in err_str for keyword in ["name", "resolve", "getaddrinfo"]):
            return "DNS Error", "❌ FAIL", "DNS Resolution Failed (Hostname does not exist)."
        
        return "Connection Error", "❌ FAIL", "Connection Refused or Network Unreachable."

    except Exception as e:
        return "Error", "❌ FAIL", str(e)


"""
Fetch domain validation data from Akamai
"""
def get_domain_validation(domain, scope, edgerc_path, section, account_override):
    
    try:
        edgerc = EdgeRc(edgerc_path)
        baseurl = edgerc.get(section, 'host')
        
        # Priority: 1. Command line flag (-a) | 2. .edgerc file | 3. None
        account_id = account_override
        if not account_id:
            try:
                account_id = edgerc.get(section, 'account_key')
            except:
                debug("No account_key found in .edgerc, and no -a flag provided. Using default accountID for API client.")
                account_id = None
        
        display_account = account_id if account_id else "Default"
        print(f"--- Account ID: {display_account}")
        
        session = requests.Session()
        session.auth = EdgeGridAuth.from_edgerc(edgerc, section)
        
        if not baseurl.startswith('https://'):
            baseurl = f"https://{baseurl}"
            
        endpoint = f"{baseurl}/domain-validation/v1/domains/{domain}"
        
        # Prepare Query Strings
        qs = {'validationScope': scope}
        if account_id:
            qs['accountSwitchKey'] = account_id
            debug(f"Using accountSwitchKey: {account_id}")
        
        response = session.get(endpoint, params=qs)
        
        if response.status_code == 200:
            return response.json()
        else:
            print(f"--- API ERROR ---")
            print(f"Status Code: {response.status_code}")
            
            try:
                error_json = response.json()
                print("Response Body:")
                print(json.dumps(error_json, indent=4))
            except Exception:
                # If the response isn't JSON, print the raw text
                print(f"Response Body: {response.text}")           
            
            if response.status_code == 404:
                print(f"Verify if {domain} is in https://control.akamai.com/apps/domain-validation/#/domains for account: {display_account}")
            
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

    # DNS CNAME Check
    cname = challenge.get("cnameRecord")
    if cname:
        actual, status, detail = get_dns_record(cname['name'], "CNAME", cname['target'])
        print(f"[DNS CNAME]")
        print(f" Verifying: {cname['name']}")
        print(f" Expected:  {cname['target']}")
        print(f" Returned:  {actual[0] if actual else 'None'}") # CNAME is unique
        print(f" Result:    {status}")
        if status == "❌ FAIL": print(f" Reason:    {detail}")
        print()

    # DNS TXT Check
    txt = challenge.get("txtRecord")
    if txt:
        actual, status, detail = get_dns_record(txt['name'], "TXT", txt['value'])
        print(f"[DNS TXT]")
        print(f" Verifying: {txt['name']}")
        print(f" Expected:  {txt['value']}")
        # Join multiple TXT records with a comma for better readability
        returned_str = ", ".join(actual) if actual else "None"
        print(f" Returned:  [{returned_str}]") 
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
        if status == "❌ FAIL": print(f" Reason:\n{detail}")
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

    validation_data = get_domain_validation(
        args.hostname, 
        args.scope, 
        args.edgerc, 
        args.section, 
        args.account
    )
    if not validation_data:
        sys.exit(1)

    name = validation_data.get("domainName")
    scope = validation_data.get("validationScope")
    status = validation_data.get("domainStatus")
    method = validation_data.get("validationMethod", "unknown")
    v_date = validation_data.get("validationCompletedDate", "Not validated")

    if status == "VALIDATED":
        print(f"✅ {name} ({scope}) was validated by {method} on {v_date}")
        return

    if status in ["REQUEST_ACCEPTED", "VALIDATION_IN_PROGRESS"]:
        challenge = validation_data.get("validationChallenge", {})
        print(f"--- DOM validation status: {status} for {name} ({args.scope})\n")
        evaluate_challenge(challenge)
    elif status in ["INVALIDATED"]:
        print(f"--- DOM validation status: {status} for {name} ({args.scope})\n")
    else:
        print(f"Unknown Domain Status: {status}")

if __name__ == "__main__":
    main()