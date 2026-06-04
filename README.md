# Akamai Domain Ownership Manager Token Check

This script takes a record you want to validate (hostname, wildcard without the `*`, or domain), compares the token provided by Akamai's DOM application to the actual records (CNAME, TXT, and HTTP) to return whether those records were found and provides some information about whether the records were found.
If they are found, but do not match the expected records, the tokens are compared to give detailed explanation about a possible mismatch.

---

## Prerequisites

This script was written and tested using **Python 3.13**.

You will need a few additional libraries:
```
pip install dnspython requests akamai-edgegrid-python
```

### Akamai API client
* Create an Akamai API client: https://techdocs.akamai.com/developer/docs/edgegrid
* A valid and active API client in Control Center
   - Optionally: the API client can have account switch key capabilities
* **Control Center User (Owner)** has to have a role with at the minimum permission: "Domain Validation (DOM) - Read Access"
* **Grant API** Domain Ownership Manager (minimum scope: READ-ONLY)
* Credentials in an `~/.edgerc` file (the file location can be overwritten)

# Usage

> ⚠️ **WARNING:** I do not recommend installing this on LGS, as there are dependencies and packages (see prerequisites) that cannot be installed on LGS.

```
dom_token_check.py [-h] -s {HOST,DOMAIN,WILDCARD} [-e EDGERC] [--section SECTION] [-a ACCOUNT] [--debug] hostname

positional arguments:
  hostname              The target domain/hostname

options:
  -h, --help            show this help message and exit
  -s, --scope {HOST,DOMAIN,WILDCARD}
                        Validation scope
  -e, --edgerc EDGERC   Path to .edgerc file (default: ~/.edgerc)
  --section SECTION     Section in .edgerc file (default: default)
  -a, --account ACCOUNT
                        Account Switch Key (overrides .edgerc account_key)
  --debug               Enable debug output
```
Example:
## Windows/VS Code
```
> python .\dom_token_check.py www.domvalidation.com -s HOST --section my_section -e ~/cred/.edgerc -a 1-0PLM9O*)
```

## Unix/Linux
Make sure the file is executable (`chmod 755 dom_token_check.py`)
```
$ python dom_token_check.py www.domvalidation.com -s HOST --section my_section -e ~/cred/.edgerc -a 1-0PLM9O
```

## Examples
If the status is VALIDATED
```
--- Account ID: 1-0PLM9O
✅ www.domvalidation.com (HOST) was validated by SYSTEM on 2025-06-12T06:46:03Z
```

If the status is REQUEST_ACCEPTED or VALIDATION_IN_PROGRESS
```
--- Account ID: 1-9ATPD
--- DOM validation status: REQUEST_ACCEPTED for www.domvalidation.com(HOST)

[DNS CNAME]
 Verifying: _acme-challenge.www.domvalidation.com
 Expected:  ac.008e062634d1d23a6f432b70454d90a4.www.domvalidation.com.validate-akdv.net
 Returned:  ac.deact-008e062634d1d23a6f432b70454d90a4-deact.www.domvalidation.com.validate-akdv.net.
 Result:    ❌ FAIL
 Reason:    No matching record found in the returned results.

[DNS TXT]
 Verifying: _akamai-host-challenge.www.domvalidation.com
 Expected:  kyTE-D_QN0I-o4sdq-sBigWLxMA9nDPwK5Nh1DZhcRXu_fFGAwTnQxV6XYEv
 Returned:  [another_TXT_record_for_akamai-host-challenge, aTXTrecordfor_akamai-host-challenge, kyTE-D_QN0I-o4sdq-sBigWLxMA9nDPwK5Nh1DZhcRXu_fFGAwTnQxV6XYEv]
 Result:    ✅ PASS

[HTTP Token]
 Verifying: https://www.domvalidation.com/.well-known/akamai/akamai-challenge/3HX-hBvTbpb3vCWT7COTVQ
 Expected:  kyTE-D_QN0I-o4sdq-sBigWLxMA9nDPwK5Nh1DZhcRXu_fFGAwTnQxV6XYEv
 Returned:  'Connection Error'
 Result:    ❌ FAIL
 Reason:    DNS Resolution Failed or Server Unreachable.

[HTTP Redirect]
 Verifying: https://www.domvalidation.com/.well-known/akamai/akamai-challenge/3HX-hBvTbpb3vCWT7COTVQ
 Expected:  https://validation.akamai.com/.well-known/akamai/akamai-challenge/kyTE-D_QN0I-o4sdq-sBigWLxMA9nDPwK5Nh1DZhcRXu_fFGAwTnQxV6XYEv
 Returned:  Connection Error
 Result:    ❌ FAIL
 Reason:    DNS Resolution Failed or Server Unreachable.
```
<br />

# Troubleshooting

## 403 Forbidden - "The client does not have the grant needed for the request"
https://community.akamai.com/customers/s/article/General-403-response-for-API

> 💡 **IMPORTANT:** There is a known limitation if the number of API restrictions a client is assigned is larger than 100. This usually happens if "All APIs" is selected instead of "Select APIs". To verify this, click on Edit API Client and check the APIs under the Details. If you have more than 100 API selected, reduce the number, or create a new API client.

# Feedback or bug
Report to lleccia@akamai.com