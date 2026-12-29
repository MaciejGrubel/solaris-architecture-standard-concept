# LAB-01: Zero-View Organizational & Specialist Auto-Inventory (`v1.2.3`)

**Economic & Institutional Hypothesis:**  
Traditional consulting and enterprise AI onboarding suffer from **Arrow's Information Paradox**: to assess organizational knowledge hygiene before commitment, external vendors often ask for access to raw files or credentials. `LAB-01` provides a **100% local, zero-dependency, read-only Python standard-library audit** (`agent_landing_autoinventory.py`) scoped strictly to `--scan-dir` (`0` outbound network sockets, `SHA-256[:10]` RAM-only fingerprinting).

## Key Technical Properties (`v1.2.2`)
1. **Strict Directory Scoping (`S6`):** Inspects only files inside `--scan-dir`; `~/.ssh` is never read unless `--include-home-ssh-pubkeys` is explicitly passed.
2. **Broader Coverage & Explicit Skip Reporting:** Scans text/code/config files, `.pem`, `.key`, `.crt`, `.xml`, `.sql`, `.properties`, and extracts XML text from office archives (`.docx`, `.xlsx`, `.pptx`, `.odt`) using Python stdlib (`zipfile` + `xml.etree.ElementTree`). Reports exact counts of files skipped due to size limit, unscanned extension, or read errors.
3. **No Double-Counting:** Provider key regexes use negative lookahead so distinct key classes are counted once.
4. **Limitations:** Purely pattern-based static inspection; does not detect encrypted/image-embedded secrets or inspect binary formats beyond XML office archives.

## Quick Run (Pure Python 3.10+, Zero Dependencies)

```bash
python3 agent_landing_autoinventory.py --scan-dir . --emit-anonymized-manifest ./anonymized_manifest.json
```
