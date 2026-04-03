# Domain Onwership Manager token check

This script takes a record you are trying to validate - hostname, wildcard (without the "*") or domain) - and compares the token generated and provided by Akamai's DOM application to the records - CNAME, TXT and HTTP - found

# Usage
```
dom_token_check.py [-h] -s {HOST,DOMAIN,WILDCARD} [--debug] hostname
```
Example:
```
python dom_token_check.py domvalapi2.laurenceleccia.com -s HOST --debug
```

```
[DEBUG] Processing Domain: domvalapi2.laurenceleccia.com

--- Current DOM validation status: VALIDATION_IN_PROGRESS for domvalapi2.laurenceleccia.com ---

[DEBUG] Running CNAME for _acme-challenge.domvalapi2.laurenceleccia.com: ['ac.notherighttoken.validate-akdv.net.']
[CNAME]
 Verifying:      _acme-challenge.domvalapi2.laurenceleccia.com
 Expected CNAME: ac.008e062634d1d23a6f432b70454d90a4.domvalapi2.laurenceleccia.com.validate-akdv.net
 Actual:         ['ac.notherighttoken.validate-akdv.net.']
 Result:         ❌ FAIL

[DEBUG] Running TXT for _akamai-host-challenge.domvalapi2.laurenceleccia.com: ['somekindofwrongtoken']
[TXT]
 Verifying:       _akamai-host-challenge.domvalapi2.laurenceleccia.com
 Expected record: G0L73dDkq0FULz27Lnp2Dl9ljcl5tsr38Mh9RNGFkOCdgR1Fi9Py3m6xnkw
 Actual:          ['somekindofwrongtoken']
 Result:          ❌ FAIL

[DEBUG] Checking URL content: https://domvalapi2.laurenceleccia.com/.well-known/akamai/akamai-challenge/6SMXg34TCBcnBp8_2KP1kg
[HTTP Token]
 Verifying: https://domvalapi2.laurenceleccia.com/.well-known/akamai/akamai-challenge/6SMXg34TCBcnBp8_2KP1kg
 Expected:  G0L73dDkq0FULz27Lnp2Dl9ljcl5tsr38Mh9RNGFkOCdgR1Fi9Py3m6xnkw
 Actual:    DNS Resolution Failed / Server Unreachable
 Result:    ❌ FAIL

[DEBUG] Checking URL redirect: https://domvalapi2.laurenceleccia.com/.well-known/akamai/akamai-challenge/6SMXg34TCBcnBp8_2KP1kg
[REDIR]
 Verifying: https://domvalapi2.laurenceleccia.com/.well-known/akamai/akamai-challenge/6SMXg34TCBcnBp8_2KP1kg
 Expected:  https://validation.akamai.com/.well-known/akamai/akamai-challenge/G0L73dDkq0FULz27Lnp2Dl9ljcl5tsr38Mh9RNGFkOCdgR1Fi9Py3m6xnkw
 Actual:    DNS Resolution Failed / Server Unreachable
 Result:    ❌ FAIL
```


# Pre-requisite
```
pip install dnspython requests akamai-edgegrid-python
```

## Akamai API client
* Have valid and active API client from Control Center
* Credentials in `~/.edgerc`
* API: Domain Ownership Manager (READ-WRITE)