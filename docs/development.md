# Development and verification

[Documentation index](index.md) · [User guide](guide.md)

```bash
# Rebuild the package and refresh the .plg MD5/SHA-256 after source/version changes
python3 scripts/build-plugin.py

# PHP / Bash / JS / JSON / XML, isolated lifecycle regressions, package consistency
./scripts/check.sh

# Browser interaction checks (needs Chrome or Chromium)
npm ci
python3 tests/browser_server.py
```

The checks need PHP CLI with SimpleXML, Python 3.9+, Node.js, ShellCheck, jq, bubblewrap and GNU coreutils, matching what Unraid ships. Regression tests run against an isolated filesystem with no network and no host GPU, and never invoke the host's driver management commands. The browser suite drives the same isolated filesystem over a local HTTP server and covers forms, the Unraid language handover, driver version notices, the notification entry point, the mobile layout, and the unresponsive, retry-after-timeout and late-response paths.

CI runs the same commands on `ubuntu-24.04` and uploads the interface screenshots it captures as a workflow artifact.
