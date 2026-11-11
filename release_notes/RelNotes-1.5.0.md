# v1.5.0 release notes

* Run `hubdns-init` to use the server's Hub connection, with browser approval when linking is needed.
* Preserve existing DNS credentials and hostnames during upgrades. Use `--force` to replace a connection after validating the replacement.
* Continue supporting `hubdns-init APIKEY FQDN` for legacy setup and custom domains.
* Publish the address and enable hourly updates after successful device initialization.
