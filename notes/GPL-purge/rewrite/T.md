<!-- SPDX-License-Identifier: MIT -->
# T: TLS trust

Who decides that a peer's certificate chain is trusted. Six old files in dine-atl, five of them deleted, and new code
in dine-art inside the imported Conscrypt: the platform's trust manager over SecTrust on iOS and over the host's root
store on Linux. Paths that start with `src/` or `tests/framework/` are under `dine-atl/`. `CONSCRYPT/` stands for
`dine-art/external/conscrypt/`, `CJ/` for `CONSCRYPT/common/src/main/java/org/conscrypt/`, `PJ/` for
`CONSCRYPT/platform/src/main/java/org/conscrypt/`. "Endpoint identification" is
`SSLParameters.setEndpointIdentificationAlgorithm`.

What other lanes and trees use of it:

- No file of another dine-atl lane names one of the six classes, and no test, no entry of `jni_calls.list` and no row
  of `doc/AOSP.md`. Apps use `X509TrustManagerExtensions`, and through reflection the class names of Conscrypt.
- libcore's `SSLContext`, `HttpsURLConnection` and `external/okhttp` in dine-art get their trust from the code of part
  2.
- `src/api-impl/android/net/SSLCertificateSocketFactory.java` (L11) uses `javax.net.ssl` only. It needs nothing.

Rules for all of it:

- **Reject by default.** No path returns normally without a positive answer for exactly this chain. Null arguments, an
  empty chain, a null element, a null or empty auth type, a certificate that can't be encoded or parsed, a failed
  allocation, an unknown result, a missing native library and every exception on the way end in a
  `CertificateException`, or in the `IllegalArgumentException` that Android documents for a null or empty chain or
  auth type. An `Error` counts too: a missing native method's `UnsatisfiedLinkError` is turned into a
  `CertificateException` by the trust code itself, since apps call it directly and catch only that.
- **No switch.** The new code has no system property, environment variable, static setter or test hook that can loosen
  or skip a check. What a test injects can only lead to a rejection.
- **Several apps share the process** (`notes/multi-app-support/design.md`). The trust code has no state that one app
  can change for another, and no cache with a key that an app controls. It holds no lock while a check runs, since a
  slow network in one app would stop the others.
- **No root from a folder that an app can write to,** on both platforms. `TrustedCertificateStore` reads
  `$ANDROID_DATA/misc/keychain`, so it goes, or loses that. `TrustManagerImpl` asks `Platform.newDefaultCertStore()` for
  every KeyStore whose type string is `AndroidCAStore`, and an app can make such an object itself: on iOS that store has
  no roots.
- **No claims beyond the code** about revocation, pinning or certificate transparency.

# Part 1: dine-atl

| File | What becomes of it | Who needs the name, and gets it from where |
|---|---|---|
| `src/api-impl/com/android/org/conscrypt/OpenSSLSocketFactoryImpl.java` | deleted | Conscrypt's boot jar; apps' okhttp reads its field `sslParameters` by reflection (string in okhttp 4.10.0, `cz.martykan.forecastie`) |
| `src/api-impl/com/android/org/conscrypt/OpenSSLSocketImpl.java` | deleted | Conscrypt's boot jar; okhttp looks the class up by name |
| `src/api-impl/com/android/org/conscrypt/SSLParametersImpl.java` | deleted | Conscrypt's boot jar; okhttp reads its field `x509TrustManager` by reflection |
| `src/api-impl/org/apache/harmony/xnet/provider/jsse/SSLParametersImpl.java` | deleted | nobody in our tree: the name is that of Androids before 4.4, and code that tries both names finds Conscrypt's |
| `src/api-impl/android/net/ssl/SSLSockets.java` | deleted | `CONSCRYPT/publicapi/src/main/java/android/net/ssl/SSLSockets.java`; okhttp 4.10.0 calls `isSupportedSocket` and `setUseSessionTickets` |

A class of the boot jar and one of the same name in `api-impl.jar` must not both exist, so the deletion and the boot
jar arrive together; the integrator wires the jar.

## `src/api-impl/android/net/http/X509TrustManagerExtensions.java`

- **What.** Gives apps the trust check that takes a host name and returns the verified chain.
- **AOSP.** `core/java/android/net/http/X509TrustManagerExtensions.java`, 17. Missing here:
  `android.security.NetworkSecurityPolicy`, `android.security.net.config.UserCertificateSource`, the `Flags` classes
  and the annotation `FlaggedApi`. dine-atl's Java is compiled against `core-all_classes.jar` and the two JUnit jars
  (`dine-atl/meson.build`), and `core-all` holds no class of Conscrypt. AOSP's lookup by method name also covers
  Conscrypt's own trust managers, because their classes and methods are public, so no new compile dependency is
  needed.
- **Contracts.**
  - *Constructor.* A trust manager whose class has no public `checkServerTrusted(X509Certificate[], String, String)`
    gets `IllegalArgumentException`. okhttp 4.10.0's `AndroidCertificateChainCleaner.buildIfSupported` constructs this
    class and has a handler that goes on without it; it then builds a chain itself from `getAcceptedIssuers()`.
  - *`checkServerTrusted(chain, authType, host)`* asks the wrapped trust manager and returns its list: the verified
    chain, leaf first, up to the root. okhttp compares its certificate pins with this list, and passes `"RSA"` as the
    auth type whatever the key is. okhttp catches `CertificateException` only, and makes it an
    `SSLPeerUnverifiedException`.
  - *The variant with `ocspData` and `tlsSctData`* looks for the five-argument method and throws
    `IllegalArgumentException` when there is none, as AOSP.
  - *No answer is a rejection.* A null or empty result, or one that isn't a list, is a `CertificateException` in both
    variants. This differs from AOSP, which hands a null on, or an empty list for it.
  - *Exceptions.* A `CertificateException` or `RuntimeException` of the wrapped trust manager comes out as it is, any
    other cause inside a `CertificateException`, as AOSP. An `IllegalAccessException` (a trust manager class that
    isn't public) is a `CertificateException`.
  - *Trust managers that are not Conscrypt's.* An app's own class with the three-argument method works through it. A
    plain `X509TrustManager` is refused by the constructor; falling back to its two-argument method would lose the
    host.
  - `isUserAddedCertificate` answers false: neither platform has a store of roots that a user added and that this
    process can read.
  - `isSameTrustConfiguration` as AOSP: true when the trust manager has no such method.
  - Leave out both `setNetworkSecurityPolicy` methods (API 37). They change the trust manager object they wrap, and an
    app can reach the process's shared default one through okhttp's reflection.
- **Threads.** Any thread. The check blocks as long as the wrapped trust manager's does (part 2).
- **Tests.** New in the framework suite, below.
- **Open entries.** :=bug-tracker::ATL-370=:: every answer comes from the wrapped trust manager. AOSP's behaviour
  fixes it.

# Part 2: dine-art, inside Conscrypt

## How Conscrypt asks for trust

Facts of the imported tree (Conscrypt 2.10.0 with our edits). The author changes none of this except where the next
sections say so.

**Client, server certificate.** BoringSSL's verify callback (`cert_verify_callback` in
`CONSCRYPT/common/src/jni/main/cpp/conscrypt/native_crypto.cc`) calls `ConscryptEngine.verifyCertificateChain`; any
pending exception afterwards means "invalid". That method rejects an empty chain and a missing trust manager, stores
peer host, port and certificates in the handshake session, then calls `Platform.checkServerTrusted(tm, chain,
authMethod, engine)`. It wraps every `Exception` that isn't a `CertificateException` in one.

- `authMethod` is `SSL_CIPHER_get_kx_name`: `RSA`, `ECDHE_RSA`, `ECDHE_ECDSA`, and `GENERIC` for TLS 1.3. A trust
  manager must accept every non-empty string.
- `tm instanceof X509ExtendedTrustManager`: the overload with the `SSLEngine` is called. For a socket,
  `ConscryptEngineSocket.DelegatingTrustManager` stands between and calls the overload with the `Socket`, passing the
  `ConscryptEngineSocket`. All of Conscrypt's sockets are of that class.
- A plain `X509TrustManager`: `Platform.checkTrusted` looks by reflection for a public method with a third parameter
  `SSLEngine` (for a socket too, since `DelegatingTrustManager` covers extended ones only), then one with a `String`
  (the session's peer host), and at last calls the two-argument method. A class that isn't public always ends at the
  two-argument one.
- A resumed session doesn't call the trust manager again. `ClientSessionContext.getCachedSession` keeps a session
  whose chain was checked without `HTTPS` identification from a connection that asks for `HTTPS`. A second
  `SSLContext.init` with other trust managers keeps the context's sessions, as on Android.

**Server, client certificate.** The same way through `Platform.checkClientTrusted`; the auth type is the leaf key's
algorithm (`RSA`, `EC`). It runs only with `setNeedClientAuth` or `setWantClientAuth`.

**`getAcceptedIssuers()`** is read in `NativeSsl`, on a server that asks for a client certificate, for the list of CA
names to send. Null or an empty array sends no names. Nothing else in Conscrypt that we build uses it. Outside, okhttp
uses it when a trust manager doesn't fit `X509TrustManagerExtensions`.

**The host.** Read as `getHandshakeSession().getPeerHost()`, on a socket or an engine. It is set before the trust
manager is called.

- Socket made from a host name, or layered with `createSocket(socket, host, port, autoClose)`: that name. The SNI name
  of `SSLParameters.setServerNames` or a later `setHostname` replaces it.
- Unconnected socket: `connect` takes the `InetSocketAddress`'s host string, which is an address in digits when the
  app gave only an `InetAddress` without a name.
- Socket made from an `InetAddress`: the name the address was looked up by, else its digits
  (`Platform.getOriginalHostNameFromInetAddress`). No reverse lookup.
- Engine: the host given to `createSSLEngine(host, port)`, null for `createSSLEngine()`.
- `getHandshakeSession()` is null outside a handshake. `TrustManagerImpl` then throws `CertificateException`.

**`TrustManagerImpl`.**

- It checks the host only when endpoint identification is `HTTPS` (any case), with
  `Platform.getDefaultHostnameVerifier()`, which our edit fixed to okhttp's `OkHostnameVerifier` (AOSP 17's: no common
  name, no characters outside ASCII), not the replaceable default of `HttpsURLConnection`. A verifier set on the object
  or with the static `Conscrypt.setDefaultHostnameVerifier` comes first; nothing in our tree sets one. Other algorithm
  names are ignored. A null host under `HTTPS` fails.
- The name to check is the session's `getEchNameOverride()` when that isn't null (`ConscryptSession`), else the peer
  host.
- The overloads without socket and engine, the three-argument one with a host included, never check the host against
  the certificate. Host-only uses there are pinning (no pin manager is set) and transparency.
- A plain `Socket` or null in the `Socket` overload counts as "no session, no host".
- Null or empty chain or auth type: `IllegalArgumentException`. An exception in its constructor is kept, and every
  later check throws `CertificateException` with it as cause. In that state `getAcceptedIssuers()` throws
  `NullPointerException`: don't let callers see that.
- Transparency: with a host, for a server's chain, and where its `ConscryptNetworkSecurityPolicy` demands it, it
  throws `CertificateException`, since we ship no list of logs. It takes libcore's policy when it is constructed, so a
  policy set later isn't seen by an existing object.
- For a `KeyStore` whose type is `AndroidCAStore` it doesn't read the roots at once but asks a `ConscryptCertStore`:
  `getTrustAnchor(c)` returns the root with the subject and public key of `c`, or null; `findAllIssuers(c)` returns
  the roots that signed `c`, as an empty set when there are none. Other KeyStores are read in the constructor. An
  app's empty KeyStore has no roots and rejects everything.
- It keeps the intermediates of chains it accepted. They are not trusted by themselves.

**Entry points for the default.** `TrustManagerFactoryImpl.engineInit(KeyStore)` with null takes
`Platform.getDefaultCertKeyStore()`; `engineGetTrustManagers()` returns one `TrustManagerImpl`, and throws
`IllegalStateException` before `init`. `SSLParametersImpl.getDefaultX509TrustManager()` makes a
`TrustManagerFactoryImpl` with a null KeyStore itself (our edit: not from the provider list, which an app can change)
and keeps the first `X509TrustManager` of the result for the process; `SSLContext.init(km, null, sr)` and the default
`SSLContext` use it. `JSSEProvider` lists `TrustManagerFactory.PKIX`, its alias `X509` and `KeyStore.AndroidCAStore`.
`PJ/TrustedCertificateStore.java` (`Platform.newDefaultCertStore`) and `PJ/TrustedCertificateKeyStoreSpi.java` are
Android's roots in one folder per device, which neither platform has.

## What to deliver

### Which trust manager an app gets

- `TrustManagerFactory` `PKIX` (and `X509`) after `init((KeyStore) null)`, and the default trust manager: the
  platform's. On iOS the factory must reach it without `AndroidCAStore`. `IllegalStateException` before `init` stays,
  and so does `InvalidAlgorithmParameterException` for `ManagerFactoryParameters`.
- After `init(keyStore)` with the app's store: `TrustManagerImpl` over that store, on both platforms. It never asks
  the platform's roots, except on Linux for a store of the type `AndroidCAStore`, which is those roots.
- Each call of the factory gives an object of its own, or one without any state that can change.

### iOS

- **What.** A public class that extends `X509ExtendedTrustManager` and has the two extra public `checkServerTrusted`
  methods of `CJ/ConscryptX509TrustManager.java` (with a host; with OCSP data, SCT data and a host), which return the
  verified chain. `X509TrustManagerExtensions` finds them by name; a class that isn't public can't be called that way.
- **Host** (changed 2026-12-25: before, a known host was always checked). Only under endpoint identification `HTTPS`
  does a name go into the policy: `getEchNameOverride()` when set, else the peer host. Null or empty: reject. Without
  identification the policy has no name, and the `String` argument serves the transparency policy only, as in
  `TrustManagerImpl`.
  - Whether the host is checked is decided once, in Java, and passed on. NULL is a valid argument of
    `SecPolicyCreateSSL` and means no host check, so a name whose `CFString` can't be made rejects. Convert from UTF-16
    with its length. A name with a NUL character, or of dots only, rejects.
  - A `ConscryptEngineSocket` or an engine whose handshake session is null: `CertificateException`, whatever the
    identification. A null or plain `Socket`: no host. A null engine: reject. A null host string: no host.
- **Server chain.** `SecPolicyCreateSSL(true, host)` with the name under identification, else with NULL (changed
  2026-12-25); then nobody has checked the host yet, as on Android.
- **Client chain** (`checkClientTrusted`, all overloads): `SecPolicyCreateSSL(false, NULL)`. With endpoint
  identification `HTTPS` the peer host goes in, as `TrustManagerImpl` checks it there too. The header says only what
  true means ("SSL server certificates"); that false means client certificates is unchecked.
- **All overloads evaluate the chain,** the two-argument ones too, with or without a host.
- **Result.** Success is `SecTrustEvaluateWithError` returning true, nothing else. The returned list is
  `SecTrustCopyCertificateChain` read after that success, converted back to `X509Certificate`s; NULL, an empty chain,
  a first element that differs from the leaf given, or a certificate that can't be converted rejects.
- **Error.** The `CertificateException` holds the error's domain and code besides its description, which iOS
  translates, and the name in the policy when there is one (since 2026-12-25; `dine-0015-trust` reads it).
- **`getAcceptedIssuers()`** returns an empty array: iOS doesn't list its roots.
- **Transparency.** The same condition as in `TrustManagerImpl`: a server's chain, a known host, and a policy that
  demands it: reject, before or after the evaluation. Read libcore's policy at each check. Don't take the interface's
  `setNetworkSecurityPolicy` for real: its default does nothing, and a real one would let one app change a shared
  object.
- **Threads.** The check runs on the thread that calls, usually the one doing the handshake, and blocks it. Nothing
  goes to the main queue. Conscrypt's handshake holds the engine's lock during the check (`ConscryptEngine.unwrap` and
  `wrap`), so:
  - socket, engine and session are read on the calling thread; another thread that asks them would wait forever;
  - `close()` from another thread waits until the evaluation is over (by reading, not run).

  An app that calls from its own main thread blocks that thread for as long as the evaluation takes, network included.
  It gets no exception: Dine's `StrictMode` detects nothing, and AOSP's direct call has no thread check either. An
  app's main thread in Dine is a pthread of its own; no app's Java runs on UIKit's thread (`CLAUDE.md`, "Forks and
  builds").

**Security.framework**, from the SDK's headers. All pointers are non-null unless said otherwise; our minimum is iOS
17.4, so every function below is available.

| Function | Facts |
|---|---|
| `SecCertificateCreateWithData(allocator, data)` | NULL when the data isn't a DER certificate; the caller releases |
| `SecPolicyCreateSSL(server, hostname)` | `hostname` may be NULL; "the policy will require the specified hostname to match the hostname in the leaf certificate"; the caller releases. Declared non-null; check for NULL anyway |
| `SecTrustCreateWithCertificates(certs, policies, &trust)` | an array of `SecCertificateRef` or a single one; returns an `OSStatus`; `trust` is the caller's to release. `policies` may be NULL: never pass that. Pass the leaf first; the header doesn't state an order |
| `SecTrustEvaluateWithError(trust, &error)` | iOS 12. "Possibly including network access to fetch intermediate certificates or to perform revocation checking". False also when "the evaluation was unable to complete"; then `error` is set and the caller releases it. Handle a NULL error |
| `SecTrustSetNetworkFetchAllowed` | the fetch of missing intermediates is on by default with the SSL policy. AOSP doesn't fetch |
| `SecTrustCopyCertificateChain(trust)` | iOS 15. May return NULL; the caller releases the array |
| `SecTrustSetOCSPResponse`, `SecTrustSetSignedCertificateTimestamps` | optional input; not required |
| `SecCertificateCopyData(cert)` | the caller releases |

Never call `SecTrustSetExceptions`, `SecTrustSetAnchorCertificates`, `SecTrustSetVerifyDate` or `SecTrustSetOptions`.
The headers name no thread-safety for a `SecTrustRef` beyond a warning about a deprecated reader: one object per
check, used by one thread.

**The native part.**

- One new file in the module, C or Objective-C, added to `libjavacrypto` in `CONSCRYPT/Android.mk` for darwin only.
  The module's source list takes every `.cc` under `common/src/jni/main/cpp` on both platforms, so the file goes
  elsewhere or has another suffix. The build system has a rule for `.m`; no module of dine-art uses it yet.
- Function names carry the package after jarjar: `Java_com_android_org_conscrypt_<Class>_<method>`, with `JNIEXPORT`,
  since the module is compiled with `-fvisibility=hidden`. ART on iOS finds them by name:
  `tools/libexec/jni-symbols.sh` lists each force-loaded archive's `Java_*` names under its one
  `JNI_OnLoad_<library>`. Add no second hook.
- Plain natives, not `@FastNative` or `@CriticalNative`: a blocked one would stop the garbage collector for every app.
  No critical array is held during the evaluation.
- A Java thread has no autorelease pool: code that calls into Apple's frameworks brings its own
  (`src/backends/system/ios/keystore.m` shows how).
- Every JNI call that can fail is checked, with no evaluation while an exception is pending.
- The app already links `Security` (`apps/Dine/Sources/CArtBridge/module.modulemap`).
- `NativeCrypto.checkAvailability()` loads the library; the first use of the class may come before any other of
  Conscrypt.

### Linux

- The factory's result is `TrustManagerImpl`, validating against the host's root store.
- The store is the first that exists of `/etc/ca-certificates/extracted/tls-ca-bundle.pem` (Arch),
  `/etc/ssl/certs/ca-certificates.crt` (Debian), `/etc/pki/tls/certs/ca-bundle.crt` (Fedora).
- No file, an unreadable one, or one without a certificate: no roots. Every connection fails with an error whose
  message names the paths. `TrustManagerImpl`'s own message for an unknown root names none. `getAcceptedIssuers()` is
  then empty and doesn't throw.
- `KeyStore.getInstance("AndroidCAStore")`, `load(null, null)`: the same roots, read-only, with the results of
  `PJ/TrustedCertificateKeyStoreSpi.java`: aliases start with `system:`, `isCertificateEntry` true, `isKeyEntry`
  false, every change throws `UnsupportedOperationException`. On a missing store it is empty. An app may pass it to
  `TrustManagerFactory.init`, and gets the platform's trust.
- Reading: the Arch bundle has a comment line before each certificate and 113 of them here.
  `OpenSSLX509CertificateFactory.generateCertificates` stops silently at the first entry it can't read and can add a
  null to its list. A broken entry must not hide the rest, and a null is no root.
- The roots may be read once per process: the paths are fixed, no app chooses them.

### `AndroidCAStore` on iOS

The provider doesn't list it: `KeyStore.getInstance("AndroidCAStore")` throws `KeyStoreException` with a
`NoSuchAlgorithmException` as cause. Nothing there can list the roots, and an empty store would look like an answer.

### How code tells the platforms apart

- *Java:* at run time. The boot jars are built once, on Linux, and shipped to both, so the iOS class with its native
  method is in Linux's jar too. `Runtime.librariesLinkedIn()` in libcore compares `Libcore.os.uname().sysname` with
  `"Darwin"`; Conscrypt's `Platform` has `android.system.Os`. The property `os.name` is `Linux` on both.
- *C:* `#if defined(__APPLE__)` (`libcore/luni/src/main/native/libcore_io_Linux.cpp`).
- *Makefile:* `ifeq ($(HOST_OS),darwin)`, as `CONSCRYPT/Android.mk` does.

### Who checks the host

| Case | On Android | Here |
|---|---|---|
| `HttpsURLConnection` | okhttp, after the handshake: `Connection.connectTls` calls the connection's `HostnameVerifier` with the URL's host. It sets no endpoint identification | the same (changed 2026-12-25: on iOS SecTrust checked the host before that) |
| `SSLSocket` or `SSLEngine` with `HTTPS` | `TrustManagerImpl`, in the handshake | Linux the same; iOS SecTrust with the host, and no host rejects |
| `SSLSocket` or `SSLEngine` without | nobody: the app has to | the same (changed 2026-12-25: on iOS SecTrust checked a known host) |
| an app's own okhttp | okhttp's `HostnameVerifier` after the handshake (read in okhttp 2; 3 and 4 unchecked) | as `HttpsURLConnection` |
| an app's plain `X509TrustManager` | nobody in the handshake, not even with `HTTPS`: the check is part of `TrustManagerImpl` | the same |
| such a trust manager calling the default one's two-argument method | nobody: no host is passed | the same on both; the chain itself is still checked |
| `X509TrustManagerExtensions` with a host | nobody: `TrustManagerImpl` uses the host for policy only | the same (changed 2026-12-25: on iOS SecTrust checked it) |

So iOS and Android have one rule for names (changed 2026-12-25 by the user's decision, :=bug-tracker::ART-47=:): an
app's `HostnameVerifier` that accepts another name gets its connection. iOS still trusts roots that the user or a device
profile installed, which Android doesn't for apps of target 24 and higher, and which nothing here can tell apart.
Unchecked: whether SecTrust matches addresses in digits against the certificate's address entries, how it takes a
trailing dot, a bracketed IPv6 address or a name outside ASCII (the integrator tests these on the phone), and which
chains it refuses that Android accepts (long validity, no alternative names).

### State that is shared already

Known, and not the author's (:=multi-app::MA3=: owns them): the kept default trust manager and key manager, the default
`SSLContext`, libcore's default socket factories, `HttpsURLConnection`'s default `HostnameVerifier` (per app since 2026-12-25), the provider list
and its security properties, `Conscrypt.setDefaultHostnameVerifier`, `setNetworkSecurityPolicy` of the kept
`TrustManagerImpl`, and `NetworkSecurityPolicy`. The default `SSLContext` also takes its trust store from the system
property `javax.net.ssl.trustStore` (`DefaultSSLContextImpl`), as on Android. Nothing in dine-atl sets a policy, so none
demands transparency unless a test or an app sets one. `CertBlocklistImpl` reads block lists under
`$ANDROID_DATA/misc/keychain`; they can only reject.

## Tests

**Runtime suite.** A new authored test in `dine-art/tests/runtime/authored/`: `dine-0015-trust` (`dine-0013-tls` and
`dine-0014-crypto` are the integrator's). `src/Main.java`, `expected.txt`, `info.txt`;
`dine-art/tests/runtime/README.md` has the rules.

- To run on the phone it goes on the `[ios]` list in `dine-art/tests/runtime/corpus.toml`: no command line, no file
  beside the jar, all threads ended before `main` returns, output that ends with a newline. The room has no phone; the
  integrator runs it there.
- Test code is compiled against `core-all_classes.jar`: classes of `com.android.org.conscrypt` only by reflection.
- Print the test's own words, never the text of an exception that a platform makes (:=bug-tracker::ART-37=:).
- *Certificates:* no neighbour in the runtime suite has any; `dine-0003-https` uses public servers. The package suite
  commits its two test keystores (`dine-atl/tests/package/keys/`). Do the same: a script in the test's folder makes
  them, and its output is committed. For the phone they have to be inside the jar, so as PEM strings in the Java
  source. Valid ones end far in the future, the expired one ended in the past, none has an address to fetch an issuer
  from. `ChainStrengthAnalyzer` refuses SHA-1 and MD5 signatures and RSA keys under 1024 bits.
- *Cases:* valid chain, expired, self-signed, untrusted root, wrong host, empty chain, null arguments, an injected
  evaluation error, the two-argument `checkServerTrusted`, a missing root store, `AndroidCAStore`, an app's KeyStore.
  Also: a null element in the chain, a policy that demands transparency, and the iOS class on Linux, where its native
  is missing: it must reject.
- *Root store under test:* an object of the store or trust manager made for another path, by reflection, affects only
  itself. No static setter.
- *What the phone can't prove with these certificates:* the platform's trust manager rejects every test chain there
  because of the unknown root, whatever else is wrong with it. So "expired" and "wrong host" prove their check only
  over an app's KeyStore. A chain that iOS accepts needs a public server; `dine-0003-https` has one, with a wrong host
  too, under `--network`.
- A rejection counts after a run in which the test failed with the check broken.

**Framework suite.** `X509TrustManagerExtensions` with a good and a bad chain, in `tests/framework/` (`basics` or
`platform`; both run on Linux only). The good chain comes from a `TrustManagerFactory` over a KeyStore with the test's
root. Also: the returned list is the chain from the leaf to the test's root though the test
sends it without the root, a plain `X509TrustManager` gets
`IllegalArgumentException`, an app's class with the three-argument method is asked with the host.

**Not the author's.** Tests of connections: HTTP/1.1, HTTP/2, TLS versions, resumption, closing during a read, and the
changes to `dine-0003-https`. The integrator writes them.

## Open entries

- :=bug-tracker::ATL-370=:: part 1. AOSP's behaviour fixes it.
- :=bug-tracker::ART-37=:: iOS translates its error text. The author's test prints none; the integrator mends
  `dine-0003-https`.
- :=general-todo::ART-31=:: `dine-0003-https` rests on badssl.com's hosts staying as they are. It stays open.
