---
name: quantum-safe-migration
description: Migrate a codebase to post-quantum cryptography (hybrid ML-KEM key exchange, ML-DSA and SLH-DSA signatures) without breaking it. Inventories every crypto use, ranks it by harvest-now-decrypt-later risk, applies the smallest safe change, then proves the result with tests and live TLS handshake checks.
tags: [security, cryptography, post-quantum, migration, tls, refactoring, compliance]
---

## Overview

A large quantum computer breaks RSA, Diffie-Hellman, and elliptic-curve crypto with Shor's algorithm. Nobody has one yet. That does not make this a future problem, because an attacker can record your TLS sessions today and decrypt them later. People call that harvest now, decrypt later. Anything with a confidentiality lifetime past 2035 is already exposed: health records, legal archives, source code, long-lived tokens, backups.

NIST published the replacements in August 2024. FIPS 203 is ML-KEM, the key encapsulation mechanism that was Kyber. FIPS 204 is ML-DSA, the lattice signature that was Dilithium. FIPS 205 is SLH-DSA, the hash-based signature that was SPHINCS+. NIST IR 8547 sets the direction for classical algorithms: deprecated around 2030, disallowed after 2035.

This skill drives the migration as an engineering task, not a research project. It splits the work into inventory, risk ranking, hybrid rollout, and verification. The default posture is hybrid, meaning you keep X25519 or P-256 and add ML-KEM on top, so a flaw in the new lattice math cannot make you less safe than you are today. The skill is deliberately conservative about signatures, because certificate and signature sizes grow by kilobytes and that breaks things in ways key exchange does not.

Scope note: this is about protecting data and code signing. It has nothing to do with cryptocurrency.

## Usage

Use this skill when:

- A service terminates TLS, calls an internal API over mTLS, or opens SSH or VPN tunnels, and you need the key exchange hardened.
- Data you store or transmit stays sensitive past 2035, and you need a path off RSA or ECDH key wrapping.
- Someone asks for a cryptographic bill of materials, a PQC readiness answer, or evidence for an audit against NIST IR 8547 or CNSA 2.0.
- You are picking a signature scheme for firmware, container images, software releases, or a root of trust that will outlive the hardware.
- A dependency or library upgrade touches crypto and you want the migration done in the same change.
- You inherited code with MD5, SHA-1, 3DES, RC4, ECB mode, or hardcoded keys, and want the classical cleanup and the quantum work planned together.

Do not use this skill when:

- You need symmetric-only changes. AES-256-GCM, ChaCha20-Poly1305, SHA-384, and HMAC are fine against quantum attacks. Grover's algorithm gives a square-root speedup that AES-256 already absorbs. Switching AES-128 to AES-256 is cheap and reasonable, but it is not a PQC migration.
- You are tempted to write your own ML-KEM or ML-DSA. Use a vetted implementation. Lattice code is full of timing and rejection-sampling traps.
- The system is in a certified FIPS boundary and the module has no PQC-validated version yet. Plan it, record the blocker, do not ship a non-validated provider into a certified path.
- You want to drop the classical algorithm and go PQ-only on a public endpoint. That is an availability risk and a cryptanalysis risk. Stay hybrid.
- The real problem is key management, rotation, or secrets in git. Fix that first. New math does not help a key sitting in a repo.

## Process

### Phase 1, build the inventory

Find every place crypto is used before changing anything. Search code, config, and infrastructure.

bash
# Primitives and APIs in source
rg -n --stats -i \
  -e 'RSA|rsa_|RSAPrivateKey|PKCS1|OAEP' \
  -e 'ECDSA|ECDH|secp256|prime256v1|P-256|P-384|X25519|Ed25519' \
  -e 'DiffieHellman|dhparam|DH_' \
  -e 'MD5|SHA1|sha-1|DES|3DES|RC4|Blowfish|ECB' \
  -e 'generate_private_key|KeyPairGenerator|crypto.generateKeyPair|subtle.generateKey'

# Config, certs, and transport policy
rg -n -e 'ssl_ciphers|cipher_suites|MinVersion|TLSv1\.[01]|ssl_protocols' \
  --glob '*.{conf,yaml,yml,json,toml,tf,properties,ini}'
fd -e pem -e crt -e key -e p12 -e jks -e pfx

# What the certs actually are
for f in $(fd -e pem -e crt); do
  echo "== $f"; openssl x509 -in "$f" -noout -subject -issuer -enddate \
    -text 2>/dev/null | rg -i 'Public Key Algorithm|Signature Algorithm|Public-Key:'
done


Record each finding in one table. Keep it in the repo as `docs/crypto-inventory.md` so it stays reviewable.

| Location | Algorithm and params | Purpose | Data lifetime | Owner of the other side | PQ risk | Action |
|---|---|---|---|---|---|---|

The last column is the point of the exercise. "Other side" matters more than anything else, because you can only negotiate what your peer supports.

If the team wants a machine-readable artifact, produce a CycloneDX 1.6 CBOM. It carries crypto-asset components, so the inventory can live in the same supply chain tooling as the SBOM.

### Phase 2, rank by risk, not by count

Sort findings into four buckets and work top down.

1. Long-lived confidentiality over a network. TLS and VPN sessions carrying data that stays sensitive for years. Highest priority, because recorded traffic is decryptable later. Fix with hybrid key exchange.
2. Key wrapping and encryption at rest using RSA-OAEP or ECIES. Stored ciphertext is a recording that never expires. Fix with ML-KEM encapsulation, or move to a KMS that already offers it.
3. Long-lived roots of trust. Firmware signing keys, release signing keys, offline CAs, anything you cannot rotate in the field. Fix with SLH-DSA or a stateful hash signature such as LMS, since the verifier may be a bootloader you can never update.
4. Short-lived authentication. TLS certificates with 90-day lives, JWT signatures, session tokens. Lowest urgency. A forged signature needs a quantum computer now, not later, and these rotate faster than the threat arrives. Migrate after key exchange is settled.

Write the ranking down with the reasoning. Most of the review value is here.

### Phase 3, pick targets

| Current | Replacement | Form | Notes |
|---|---|---|---|
| TLS 1.3 X25519 or P-256 key exchange | X25519MLKEM768 or SecP256r1MLKEM768 | Hybrid, both run | Named groups 0x11ec and 0x11eb. Keep the classical group in the list as fallback. |
| RSA-OAEP or ECIES key wrapping | ML-KEM-768 plus the existing classical wrap | Hybrid, KDF over both shared secrets | Concatenate both secrets into one KDF. Never XOR them. |
| SSH key exchange | mlkem768x25519-sha256, or sntrup761x25519-sha512 on older OpenSSH | Hybrid | OpenSSH ships these. Check both client and server versions. |
| Firmware or release signing | SLH-DSA (FIPS 205) or LMS | Standalone or dual signature | Conservative hash-based security. Large signatures, slow signing, fast verify. |
| Code signing with a modern verifier | ML-DSA-65 (FIPS 204) | Dual signature during transition | 1952-byte public key, 3309-byte signature. Check your format's size limits. |
| TLS certificate signatures | ML-DSA-44 or ML-DSA-65 | Defer | Adds several KB per handshake. Wait for CA and ecosystem support unless you control both ends. |
| AES-128 | AES-256-GCM | Direct | Cheap hardening, not a PQC fix. |
| SHA-1, MD5 | SHA-256 or SHA-384 | Direct | Classical cleanup. Do it while you are in there. |

Parameter defaults: ML-KEM-768 and ML-DSA-65 unless a requirement says otherwise. ML-KEM-1024 and ML-DSA-87 for CNSA 2.0 and anything protecting national-security-grade data.

### Phase 4, pick the implementation, do not write one

Check what the runtime already supports before adding a dependency.

bash
openssl version                      # 3.5+ has ML-KEM, ML-DSA, SLH-DSA built in
openssl list -kem-algorithms 2>/dev/null | rg -i 'ML-KEM'
openssl list -signature-algorithms 2>/dev/null | rg -i 'ML-DSA|SLH'
go version                           # 1.24+ enables X25519MLKEM768 in crypto/tls by default
java -version                        # JDK 24+ exposes ML-KEM and ML-DSA
ssh -Q kex | rg -i 'mlkem|sntrup'
node -p "process.versions.openssl"


Rough library map, confirm the version in the actual build rather than trusting this list:

- C and C++: OpenSSL 3.5+, AWS-LC, BoringSSL, or liboqs with oqs-provider for older OpenSSL 3.x.
- Go: `crypto/mlkem` in the standard library, plus `crypto/tls` hybrid groups. Cloudflare CIRCL for more.
- Java: JDK 24+ built-ins, or Bouncy Castle 1.79+ for older JDKs.
- Rust: `ml-kem` and `ml-dsa` from RustCrypto, `aws-lc-rs`, or `liboqs-rust`.
- Python: `oqs-python`, or shell out to OpenSSL 3.5. The `cryptography` package has no PQC yet, so do not search for it.
- Node: whatever OpenSSL the binary links. Terminate TLS at a proxy instead if the linked version is old.

Prefer moving the problem to infrastructure. If a load balancer, proxy, or managed service terminates TLS, enabling hybrid there covers every client with zero application code change. Check that first. It is usually the whole fix for Phase 2 bucket 1.

### Phase 5, change code in small reviewable steps

Rules for the edits:

- One concern per commit. Key exchange config, then key wrapping, then signatures. Never bundled.
- Add the new algorithm next to the old one. Negotiate, do not replace. Remove the classical path only when telemetry shows nothing needs it.
- Keep the crypto behind an interface the codebase already has. If there is no such boundary, create a thin one in its own commit before touching algorithms.
- Version every stored ciphertext and signature envelope. Add an explicit algorithm identifier byte or field. Migration without a version tag is a one-way door.
- Keep decryption of old ciphertext working. Encrypt new data with the new scheme, read old data with the old one, and record how the backfill will run.
- Combine hybrid secrets with a KDF over the concatenation, in a fixed order, with a domain separation label. Follow the construction your TLS stack uses rather than inventing one.
- Never hold an ML-KEM or ML-DSA key in a plain string or a log line. The same key hygiene rules apply, and the keys are much larger, so they show up in buffers and dumps more easily.

Watch for size assumptions, which is where migrations actually break:

- An ML-KEM ClientHello grows past 1200 bytes and can exceed a single packet. Middleboxes, QUIC initial packets, and old TLS stacks have choked on this.
- Hardcoded buffer sizes for keys and signatures. Anything written for a 64-byte Ed25519 signature or a 256-byte RSA signature will fail.
- Database column widths, header limits, QR codes, embedded flash partitions, and JWT size caps.
- HSM and smartcard support, which usually lags by years.

### Phase 6, verify, and do not trust the diff

The migration is not done until a handshake proves it.

bash
# Does the endpoint negotiate the hybrid group?
openssl s_client -connect example.com:443 -tls1_3 \
  -groups X25519MLKEM768 </dev/null 2>&1 | rg -i 'Negotiated TLS1.3 group|Cipher|error'

# Does classical fallback still work for old clients?
openssl s_client -connect example.com:443 -tls1_3 \
  -groups X25519 </dev/null 2>&1 | rg -i 'Negotiated TLS1.3 group'

# Full posture scan, including the protocols you meant to drop
testssl.sh --full example.com:443
sslyze --certinfo --tlsv1_3 example.com:443

# SSH
ssh -vv -o KexAlgorithms=mlkem768x25519-sha256 host 2>&1 | rg -i 'kex: algorithm'


Required checks before merge:

1. Existing test suite passes with no modifications to assertions. Changed assertions mean changed behavior. Explain each one.
2. Round-trip test per migrated path: encrypt with the new scheme, decrypt it, then decrypt a stored old-format fixture.
3. Negative test that a tampered ciphertext or signature fails. ML-KEM is IND-CCA2 secure and will return a wrong-but-valid-looking key on bad input, so the construction above it must authenticate.
4. Known-answer tests against the NIST ACVP vectors for whatever primitive you call directly.
5. Handshake negotiates the hybrid group on a real connection, captured in the log.
6. Classical-only client still connects. Add it to CI.
7. Handshake latency and payload size measured before and after, with numbers in the pull request.
8. Interop against one peer you do not control.

### Phase 7, report

Write the summary into the pull request and the inventory doc:

- Table of what changed, with file, old algorithm, new algorithm, and the test that covers it.
- What stayed classical, and the specific blocker for each, with an owner and a date.
- Measured handshake size and latency delta.
- Residual risk, meaning data already on the wire that an attacker may have recorded before today.
- Next review date tied to library and CA support, not to a vague future.

## Prompt

Copy this into an agent session. Replace the bracketed parts.


You are migrating this codebase to post-quantum cryptography. Work in phases and
stop after each one for my review. Do not make a change I have not approved.

Target: [repo path or service name]
Constraints: [languages, runtime versions, FIPS requirement, peers you do not control]
Default parameters: ML-KEM-768 for key exchange, ML-DSA-65 for signatures,
SLH-DSA or LMS for anything a bootloader verifies. Hybrid everywhere, meaning the
classical algorithm stays and the post-quantum one is added alongside it.

PHASE 1, INVENTORY. Search source, config, infrastructure-as-code, and
certificates for every use of RSA, ECDSA, ECDH, Diffie-Hellman, X25519, Ed25519,
MD5, SHA-1, DES, 3DES, RC4, ECB mode, and any key generation call. Output one
markdown table: file and line, algorithm with parameters, what it protects, how
long that data stays sensitive, who controls the other side of the connection,
quantum risk as high / medium / low, and proposed action. List what you could not
determine. Do not change any file in this phase.

PHASE 2, RANK. Sort the findings into four buckets and justify each placement in
one sentence:
  1. long-lived confidentiality over a network, highest priority because recorded
     traffic can be decrypted later
  2. key wrapping or encryption at rest, because stored ciphertext never expires
  3. long-lived roots of trust that cannot be rotated in the field
  4. short-lived authentication, lowest priority
Then tell me which findings are symmetric-only and need no PQC work at all.

PHASE 3, PLAN. For each high and medium finding, propose the smallest change that
works. Check first whether a proxy, load balancer, or managed service terminates
the connection, because enabling hybrid there beats changing application code.
Confirm the installed library versions actually support the algorithm by running
version and capability commands, and show me the output. If support is missing,
say so and name the blocker instead of adding a dependency on your own.
Flag every size assumption the change would break: buffer lengths, database
columns, header limits, packet and MTU limits, HSM support.

PHASE 4, IMPLEMENT. One concern per commit, smallest diff that passes tests.
Rules you must follow:
  - add the post-quantum algorithm alongside the classical one, never instead of it
  - combine hybrid shared secrets with a KDF over their concatenation in a fixed
    order with a domain separation label, never by XOR, and follow the construction
    the TLS stack already uses
  - add an explicit algorithm version field to every stored ciphertext or signature
    envelope you touch
  - keep decryption of existing data working, and describe the backfill
  - never implement a primitive yourself, always call a vetted library
  - never log or stringify a private key

PHASE 5, VERIFY. Run the existing test suite unmodified and report the result. If
you changed any assertion, list it and explain why. Add: a round-trip test per
migrated path, a decrypt test against an old-format fixture, a negative test for
tampered input, and known-answer tests against NIST ACVP vectors for any primitive
called directly. For network paths, run a live handshake with the hybrid group
forced and paste the negotiated group, then repeat with a classical-only group to
prove fallback still works. Measure handshake size and latency before and after.

PHASE 6, REPORT. Give me a table of what changed and the test covering each row,
a list of what stayed classical with the specific blocker and an owner for each,
the measured performance delta, and the residual risk from traffic already sent.
Say plainly what is not done.

If any phase reveals that the safe change is larger than the task allows, tell me
and stop. Do not ship a partial hybrid construction.


### Short version for a single file or endpoint


Review [file or endpoint] for quantum-vulnerable cryptography. Report the algorithm
and parameters, what it protects, whether recorded traffic or stored ciphertext is
exposed to harvest-now-decrypt-later, and the smallest hybrid change that fixes it.
Keep the classical algorithm in place. Name the library and version that provides
the post-quantum side, and verify it is installed before proposing the change.
Then show me the test and the live handshake check that would prove it works.


## Reference

Standards: FIPS 203 (ML-KEM), FIPS 204 (ML-DSA), FIPS 205 (SLH-DSA), NIST IR 8547 for the classical deprecation timeline, NSA CNSA 2.0 for national-security requirements, RFC 8391 (XMSS) and RFC 8554 (LMS) for stateful hash signatures.

TLS named groups: `X25519MLKEM768` is 0x11ec and `SecP256r1MLKEM768` is 0x11eb. The older `X25519Kyber768Draft00` at 0x6399 is pre-standard and should be removed, not kept as fallback.

Verification tools: `openssl s_client -groups`, `testssl.sh`, `sslyze`, `nmap --script ssl-enum-ciphers`, `ssh -Q kex`, and the NIST ACVP test vectors.

Common mistakes this skill exists to prevent: going PQ-only and losing clients, XOR-combining hybrid secrets, writing ciphertext with no algorithm version field, implementing a lattice primitive by hand, migrating short-lived JWT signatures before long-lived key exchange, and declaring the work done from a code diff without a single real handshake.
