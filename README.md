# Domain Onwership Manager token check

This script takes a record you are trying to validate - hostname, wildcard (without the "*") or domain) - and compares the token generated and provided by Akamai's DOM application to the records - CNAME, TXT and HTTP - found

# Usage
```
dom_token_check.py [-h] -s {HOST,DOMAIN,WILDCARD} [-e EDGERC] [--section SECTION] [-a ACCOUNT] [--debug] hostname
```
Example:
```
python dom_token_check.py domvalapi2.laurenceleccia.com -s HOST --section my_section -e ~/cred/.edgerc -a 1-599
```

```
--- Current DOM validation status: REQUEST_ACCEPTED for domvalapi2.laurenceleccia.com ---

[DNS CNAME]
 Verifying: _acme-challenge.domvalapi2.laurenceleccia.com
 Expected:  ac.008e062634d1d23a6f432b70454d90a4.domvalapi2.laurenceleccia.com.validate-akdv.net
 Returned:  ['ac.notherighttoken.validate-akdv.net.']
 Result:    ❌ FAIL
 Reason:    No matching record found in results.

[DNS TXT]
 Verifying: _akamai-host-challenge.domvalapi2.laurenceleccia.com
 Expected:  JrujKbwLYb3XcFJO9Yy5uwAou7xvRocGn7uDan7wU49-DYw321JfDmKopIxraWim6A
 Returned:  ['somekindofwrongtoken']
 Result:    ❌ FAIL
 Reason:    No matching record found in results.

[HTTP Token]
 Verifying: https://domvalapi2.laurenceleccia.com/.well-known/akamai/akamai-challenge/Tgh14KET5zEw6b_nzfMtvg
 Expected:  JrujKbwLYb3XcFJO9Yy5uwAou7xvRocGn7uDan7wU49-DYw321JfDmKopIxraWim6A
 Returned:  'JrujKbwLYb3XcFJO9Yy5uwAou7xvRocGn7uDan7wU49-DYw321JfDmKopIxraWim6a\n'
 Result:    ❌ FAIL
 Reason:    Case mismatch at index 65: 'a' should be 'A'.

[HTTP Redirect]
 Verifying: https://domvalapi2.laurenceleccia.com/.well-known/akamai/akamai-challenge/Tgh14KET5zEw6b_nzfMtvg
 Expected:  https://validation.akamai.com/.well-known/akamai/akamai-challenge/JrujKbwLYb3XcFJO9Yy5uwAou7xvRocGn7uDan7wU49-DYw321JfDmKopIxraWim6A
 Returned:  Status 200
 Result:    ❌ FAIL
 Reason:    Expected 3xx redirect.
```


# Pre-requisite
```
pip install dnspython requests akamai-edgegrid-python
```

## Akamai API client
* Have valid and active API client from Control Center
* Credentials in an `~/.edgerc` file (the file location can be overwritten)
* API: Domain Ownership Manager (READ-WRITE)