<!-- SPDX-License-Identifier: MIT -->
# The check of a signed package

What this is for: an app that installs a package runs the check of its signature in itself, so everything there that an app can replace, register, subclass or write is a way to have a forged package accepted. This lists each of them and its state on 2026-12-27; a change to the check starts here. :=atl-port::M8a=: replaces the check by a verification of the whole file's bytes (:=bug-tracker::ATL-495=:), and this file goes with it.

The path: `PackageParser.loadCertificates`, `JarVerifier`, `ManifestEntryVerifier`, `SignatureFileVerifier` (its constructor and `process` are "the window", between `Providers.startJarVerification` and `stopJarVerification`), `PKCS7`, `SignerInfo`, then Conscrypt or BouncyCastle (BC). It runs on the thread that installs, in the installing app.

Boundary: ordinary Java calls, hidden and `sun.*` API included. Not covered: private fields by reflection, native code.
Sources: the code, a trace of the check, a list of the writable public static fields in the boot jars, five reviews. The trace (2026-12-27, Linux, an EC, an RSA and a DSA signer, signed attributes too, first and later checks in a VM) holds 1642 methods; what they read of a run or of the VM is in this table. Not traced: a timestamp token, an extension request, a logger that is on. "(m)" marks a test that failed in a run with the guarding line undone. "By reading" marks a line that no run confirms.
"Rule" below: code of an app that runs inside the window can neither end it nor change its providers (dine-0051 `inside()` (m)).

| What | An app can | State |
|---|---|---|
| Provider list | insert, remove, reorder | the window has its own list; dine-0051 "jar verification", package rows `forged_*` (m) |
| Provider objects of the window | `put`, `clear`, lock them | new fixed copies for each window; dine-0051 "while an app holds what it got there" |
| Loading of those providers | make the first load fail for good | copied from the VM's list in `Providers`' initializer; no row |
| The thread's list | `begin-`, `endThreadProviderList`, `stopJarVerification` before or inside | they throw inside, a flag instead of a count; dine-0051 "a verification that nobody started" and `inside()` |
| Names of algorithm OIDs | define `NONE` for a digest by an alias | names of the fixed providers only; dine-0051 "1.2.3.4 is", "a signature" (m) |
| `Security` properties | set `jdk.jar.disabledAlgorithms` | the platform's and the run's must both permit (m). `security.provider.N`, set before the first use of any provider in a VM without `-Xone-process`, can name Conscrypt "BC": the check goes by class, not by name (by reading). Other properties: no read found |
| Provider class names | bring a class of a missing name (`VerificationProvider`) | the trace has no class lookup but the fixed providers' engines; package row `forged_verification` |
| `CertificateFactory.X.509` | bring one | looked up in the window; dine-0051 "certificates by" |
| `X509Key`'s provider `SUN` and its class name | insert a provider `SUN` | the window's list has none, and the trace has no such lookup |
| `OIDMap` | register a class for an extension; the check makes an object of it | rule. `addAttribute` throws for an OID that is there, but has replaced its class by then. In the check only an extension request among a signer's attributes is read with these classes, and nothing goes by its content; the certificate's own extensions are read by Conscrypt |
| BC's constraints | its `check()` is called for a DSA key | rule. It can only refuse |
| BC's parameters (curves, `Map`, `Set`, implicit curve) | its objects are called | out of reach: BC offers DSA only inside the window (dine-0051 "by BC" (m)) |
| BC's converters, style of names, random | set them | per run; not on the way of a verification, by reading |
| BC's marks for tested RSA moduli and curve fields | pretend that a number was tested | per run; they skip a test of that signer's own numbers |
| BC's tables on a named curve's base point | store a table of its own, `ECCurve.precompute` | out of reach, as above, and it was before: `Signature` stops when Conscrypt refuses a key and never asks BC for an EC one (shown by a run). Also the curves with their base points are each run's own (dine-0051 "a base point's table" (m)) |
| BC's default DSA and DH parameters | write into the array | copies per run (dine-0051); not used by a check |
| `DSAUtil.dsaOids`, `RSAUtil.rsaOids` | nothing now | private since :=MA3::T16=:. No row: a test can't name a private field |
| `X509Name`'s public tables (BC) | write into them | text of names only; not on the way |
| `Signature`'s notes by class name | bring a class of the same name | per run; a wrong note makes the lookup fail |
| System properties, a `Properties` of its own | its `getProperty` is called | rule. The trace has one read, of `java.protocol.handler.pkgs` (next line) |
| Handlers for URLs, by a factory or by the property | called for the platform's own data, in the boot jars, at its first use | rule, by reading. The data comes from the boot jar whatever the handler is. With several apps in one process it is loaded at the VM's start |
| `CloseGuard`'s reporter and tracker | they are called | rule, by reading |
| Loggers, handlers, levels | its handler is called | rule |
| `SecurityManager` | nothing | `System.setSecurityManager` throws |
| `Locale` | set the default | names go by `Locale.ENGLISH` or `US`. The default counts for a URL's protocol and for the calendar of a date, neither of which decides. |
| Charsets | a `CharsetProvider` whose charset has the alias `UTF-8` | until :=MA3::T16=: the VM's cache took it under each of its names, and a changed package counted as signed by the first signer; now the cache takes the platform's charsets only, and an app's is found by the name it was asked for, which the platform lacks. dine-0053, dine-0054, `forged-charset` (m) |
| The thread's cache of decoders and encoders | fill it with coders of its own charset named `UTF-8` | not asked: the texts of the check are read without it. Shown by a run in both process modes, the signer's name as a BMP string too; no row. :=bug-tracker::ART-90=: |
| Context class loader, `Thread` subclass | override | asked for the handler of a URL (above) and, by reading, for a charset |
| Digests of the entries | | `ManifestEntryVerifier` asks a fixed copy of Conscrypt that nobody gets. ATL asks it for `AndroidManifest.xml` only: ATL-495 |
| The result (signers, certificates) | | platform classes; `PackageParser` reads them after the window |
| The file | change it during or after the check | open, older than :=MA3::T16=:: ATL-495 |
