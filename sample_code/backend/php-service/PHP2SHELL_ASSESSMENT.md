# PHP2Shell assessment fixture

`src/CustomerUploadEndpoint.php` illustrates a normal PHP web endpoint that
accepts form fields and an uploaded file. It is an assessment sample, not an
exploit or a runnable vulnerability test. PHP2Shell refers to runtime issues
CVE-2026-109618 and CVE-2026-109619: affected request parsing and cleanup can
occur before application PHP code executes. The example does not itself prove
that a deployment is vulnerable, and the application's use of an upload
endpoint is not a required condition for all affected paths.

For a real assessment, inventory each deployed PHP runtime and web server,
verify the installed vendor package and its security backports, then apply the
vendor's current security updates and restart affected workers. The original
upstream fixes for these two CVEs were PHP 8.2.35, 8.3.36, 8.4.27, and 8.5.12;
later advisories and fixes also exist, so do not treat these historical minimums
as a complete current security baseline. Unsupported versions require vendor
guidance or migration to a supported release.

The PII/PQC scanner is an identifier and cryptographic-inventory tool, not a
PHP runtime version or CVE exposure scanner. It can find the PII-style field
names in this fixture, but does not confirm PHP2Shell exposure or remediation.

References:

- https://github.com/php/php-src/security/advisories/GHSA-w8hw-w9fx-j79w
- https://github.com/php/php-src/security/advisories/GHSA-6wmf-4rv5-p3rp
- https://github.com/php/php-src/security/advisories/GHSA-2fjv-p558-g82m
- https://github.com/php/php-src/releases
