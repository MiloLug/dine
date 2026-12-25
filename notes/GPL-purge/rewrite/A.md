# A: dine-art's own files

The six files of dine-art that come from neither AOSP nor OpenJDK: the C API over `libandroidfw`, the runtime half of
lambdas, and four files of the build. Paths are under `dine-art/`, except those that start with `dine-atl/`, `notes/`,
`tools/` or `out/`.

What other files use, all of it frozen:

- `dine-atl`'s C uses the C API of `libandroidfw/include/androidfw/androidfw_c_api.h`: function names, parameters, types,
  the layout of its structs, its constants. Apps don't see it.
- `libcore/ojluni/src/lambda/java/java/lang/invoke/LambdaMetafactory.java` calls `LambdaProxy.makeCallSite`.
- `tools/libexec/build-linux-stack.sh`, `tools/libexec/build-ios-art.sh`, `tools/py/dine/` and `dine-atl/meson.build` use
  the makefile's targets and variables, the installed files and the pkg-config module.

Rules of the room: it holds no compiled ART. The first thing to write is the makefile, then the C API and its header;
then `tools/dine linux build art` makes the runtime, and every other suite needs that. One build takes long, so
run it in the background, and rebuild one module by its name (`make -C dine-art <module>` with the variables that the
script passes). Makefile caveat: make doesn't track a change of flags (`CLAUDE.md`, "Forks and builds").

## `libandroidfw/include/androidfw/androidfw_c_api.h`

- **What.** A C header (C11 and C++ both include it) for AOSP's C++ library `libandroidfw`, for callers in C and
  Objective-C, on Linux and on iOS.
- **AOSP.** The structs, enums and constants are those of `libandroidfw/include/androidfw/ResourceTypes.h`,
  `AssetManager2.h`, `Asset.h`, `AssetDir.h` and `misc.h`, in the tree. Take their text and comments from there, under
  their license; the file then carries AOSP's header and a line about the port.
- **Contracts.**
  - The skeleton has every name that must exist, with its type. Struct members keep their order, names and types.
    `struct ResolvedBag`, `struct Res_value`, `struct ResTable_config`, `struct ResStringPool_span` and
    `struct resource_name` have the memory layout of the C++ types of the same meaning, since pointers are passed through
    without a copy. Check that at compile time in the `.cpp`, field offsets too where one can be asked for.
  - On Apple's platforms, C has no `<uchar.h>` and no `off64_t`: the header supplies `char16_t` for C and `off64_t`.
  - It is installed as `include/androidfw/androidfw_c_api.h`. `dine-atl` finds it through the pkg-config module, as
    `<androidfw/androidfw_c_api.h>` and as `<androidfw_c_api.h>`.
  - `Theme_resolveAttributeReference` is declared and nobody defines or calls it: leave it out.

## `libandroidfw/androidfw_c_api.cpp`

- **What.** The functions of that header. Each does one call of the C++ library; the notes say where there is more to it.
- **AOSP.** `core/jni/android_util_AssetManager.cpp` (in `out/aosp/<release>`) shows how AOSP's own natives call
  `AssetManager2`, for the version of the library in the tree.
- **Contracts.**
  - *Handles.* A C type without members stands for one C++ object: `ApkAssets`, `AssetManager`, `Theme`, `Asset`,
    `AssetDir`, `ResXMLTree`, `ResXMLParser`, `ResStringPool`, `DynamicRefTable`. NULL when the library fails to make one.
  - *Lifetime.* What a `*_new`, `*_load*`, `*_open*` returns belongs to the caller, until the `*_delete` of its type. There
    is no delete for `ApkAssets` and `AssetManager`: they live as long as the process. `Asset_delete` closes the asset
    first. A string pool that a getter returns (`AssetManager_getStringPoolForCookie`, `ResXMLTree_getStrings`,
    `ResXMLParser_getStrings`) is borrowed from its owner.
  - *Lock.* `AssetManager_lock` and `AssetManager_unlock` guard one manager, whose other functions take no lock: the callers
    hold it around them. The mutex isn't recursive.
  - `AssetManager_setApkAssets` puts the given packages, in their order, in place of the manager's. The list that
    `AssetManager2` gets need not outlive the call (check what the library's version keeps); the packages do. The parameter
    `filter_incompatible_configs` has no counterpart in this version of the library, and callers pass whatever.
    What `AssetManager2` wants around a change (an operation, see `StartOperation`) is this function's work.
  - `AssetManager_setConfiguration` sets one configuration; `AssetManager_getConfiguration` copies it out.
  - `AssetManager_getResource` and `AssetManager_resolveReference` return the cookie of the package that holds the value, or
    the library's invalid cookie, and then they leave the outputs alone. `density_override` 0 means none. The value's `size`
    is set and `res0` is 0. The last reference is the id that was resolved last, 0 when the value was no reference.
    `out_last_reference` and the other outputs are never NULL.
  - `Theme_getAttribute`: the same, without a configuration.
  - `AssetManager_getResourceId` is 0 for an unknown name; type and package may be NULL when the name holds them.
    `AssetManager_getResourceName` is false for an unknown id, and then leaves the output alone; the strings belong to the
    package, are not terminated, and each comes as 8 or as 16 bit characters, the other pointer NULL.
  - `AssetManager_getBag` is NULL for something that is no bag. The bag belongs to the manager's cache: it is valid until the
    next change of the manager.
  - `AssetManager_openNonAsset` counts from the root of the package. `AssetManager_openDir` counts from its `assets/`.
  - `AssetManager_getLocales` returns a NULL-terminated array of strings. The caller frees each string with `free()`, and
    may free the array the same way: today it can't, since the array isn't from `malloc` (:=bug-tracker::ATL-308=:). Mend
    that here, in `dine-atl/src/api-impl-jni/android_content_res_AssetManager.c` too, whose loop then frees the array.
  - `AssetManager_getDynamicRefTableForCookie` gives a handle that shares the table's ownership, and `ResXMLTree_new2` uses it
    up: every handle goes to exactly one call of it. The tree then keeps the table alive. `ResXMLTree_new` makes a tree
    without one.
  - `ResXMLTree_setTo` with `copyData` false borrows the data. `ResXMLTree_getError` and `ResStringPool_getErrors` give
    AOSP's `status_t`, 0 for no error.
  - The parser functions are `ResXMLParser`'s. Positions and ids are the library's, errors too: -1 for "none", other
    negative numbers as the library returns them.
  - `ResStringPool_string8At` and `ResStringPool_stringAt`: NULL when the pool has no such string, or not in that width, and
    then the length is not written. Otherwise the length is in characters of that width, without the terminator.
    `ResStringPool_styleAt` is NULL for a string without styles.
  - `ResolveAttrs`, `ApplyStyle` and `RetrieveAttributes` are the functions of `AttributeResolution.h`. The two with a
    result say whether the library succeeded.
  - No C++ exception leaves the library; the tree is built without them.
- **Threads.** Any thread, under the manager's lock where a manager or one of its themes is used. An asset, a tree and a
  parser belong to one thread at a time.
- **Tests.** Everything that starts an app reads its resources through this file. In particular `libandroid-configuration`
  in the native suite, and the resources rows of the framework suite's `basics` APK. `tools/dine test unit` for the lists.

## `libcore/ojluni/src/main/java/java/lang/invoke/LambdaProxy.java`

- **What.** What makes an `invokedynamic` lambda or method reference work when dex code holds an `invoke-custom`, since this
  ART and libcore have no generator of lambda classes. d8 desugars most lambdas; the boot jars and some apps have undesugared
  ones. Whether the boot jars of today have any is unchecked.
- **License.** Everything around it in the folder is OpenJDK's. Write this file new from the public contract, and put our
  SPDX line on it. Take nothing from OpenJDK's `InnerClassLambdaMetafactory`.
- **Interface.** Package-private in `java.lang.invoke`:
  `static CallSite makeCallSite(MethodHandles.Lookup caller, String samName, MethodType invokedType, MethodHandle implMethod,
  Class<?>[] markers) throws LambdaConversionException`. The class may be anything else inside. A new helper class needs a
  line in `libcore/openjdk_java_files.mk`.
- **Contract.** That of `java.lang.invoke.LambdaMetafactory` in the Java 8 API documentation:
  - The call site is constant. Its target has exactly the type `invokedType`: it takes the captured values and returns an
    object that implements the interface (the return type) and each marker that is an interface. ART checks the real type of
    the handle, not the nominal one that `asType` gives in this version: verify by a call from dex code.
  - Calling the interface's method `samName` runs `implMethod` with the captured values and then the arguments. The result
    and the arguments get the conversions of the documentation: boxing, unboxing, primitive widening, reference casts.
    Bridges need no list, since a call is found by its name.
  - A default method of the interface that isn't `samName` runs its own body, with the lambda as `this`. A default method
    that overrides nothing and is called through `super` semantics must not end in the lambda again.
  - `equals`, `hashCode` and `toString` act on the object itself: identity, the identity hash code, and any text that names
    the interface.
  - What the implementation throws reaches the caller as it is, unwrapped, checked exceptions too.
  - When the object can't be made, `LambdaConversionException` with the cause.
  - An implementation that is private, a constructor, a varargs method, an interface method, a bound receiver, or in another
    loader than the interface works, as the caller's lookup already allowed it.
- **What the runtime offers.** `java.lang.reflect.Proxy`, and in the same package `MethodHandleImpl`, `Transformers` and
  `MethodHandles.Lookup.IMPL_LOOKUP` (libcore's own, not OpenJDK's). `invokeWithArguments` fails on some handles that the
  runtime made, so test every kind of implementation.
- **Must not.** Keep a class or a loader of an app alive from a static: :=bug-tracker::ART-28=:. A cache belongs to the call
  site.
- **Tests.** None today, and no dex that we ship or test has an `invoke-custom`. Add an authored runtime test
  (`tests/runtime/authored/`, `tests/runtime/README.md`) whose dex is built without desugaring: each kind of implementation,
  captures, conversions, defaults, markers, serializable, exceptions, and a loader that can be collected. If the tools can't
  leave `invoke-custom` in, write the call in smali, as AOSP's `952-invoke-custom` does.

## `Makefile`

- **What.** The entry point of the build: settings, the default target, the lists of what we ship, the install targets, and at
  the end the include of AOSP's `build/core/main.mk`, which stays.
- **AOSP.** AOSP's own top `Makefile` is the one line that includes `build/core/main.mk`.
- **Settings that AOSP's build system reads** and that this file gives, because our tree is only a part of AOSP:
  `ANDROID_COMPILE_WITH_JACK := false`, `LOCAL_MULTILIB := none` (one architecture), `WITHOUT_CLANG := true` (the gcc build is
  the tested one), `WITHOUT_LIBCOMPILER_RT := true`.
- **Our own variables**, which callers set on the command line or in the environment. Keep the names, which start with four
  underscores where only this file reads them and with two where others do too.

| Variable | Default | Meaning |
|---|---|---|
| `____PREFIX` | `/usr/local` | where `install` puts things |
| `____BINDIR`, `____INCLUDEDIR` | `bin`, `include` | below the prefix |
| `____LIBDIR` | the distribution's library folder name (`lib`, `lib64`, `lib/x86_64-linux-gnu`), found from the linker's search path | below the prefix |
| `____INSTALL_ETC` | none | passed by our script; `grep -rn ____INSTALL_ETC` shows who reads it |
| `____TARGET` | empty | `ios`: static archives for arm64 iOS (`build/core/combo/HOST_darwin-arm64.mk`) |
| `____IOS_SDK`, `____IOS_MIN` | none | read by the combo file |
| `__VERSION` | `0.0.0` | the version in the pkg-config file |
| `__RPATH_BIN`, `__RPATH_LIB` | | read by other makefiles of the tree (`grep`): the run path of executables (relative to them, the folder with the libraries and the one with the natives below) and of libraries (their own folder) |

- **Targets.**
  - The default builds: `dalvikvm art dex2oat libjavacore libcore libopenjdk libopenjdkjvm libandroidfw`, the `-hostdex` jars
    of `core-libart core-oj apachehttp apache-xml hamcrest core-junit junit-runner bouncycastle wolfssljni okhttp`, and
    `art-standalone.pc`.
  - `____art_ios_all` builds the archives below; `install-ios` installs them. Neither depends on the other, and the script
    runs both with `____TARGET=ios`.
  - `install` depends on nothing, so that it can run as another user after the build.
  - `install_adbd` installs `adbd`, which is built by its module name.
  - `art-standalone.pc` is made from its template. The generated file is in `.gitignore`.
- **`install` puts** (from `out/host/linux-x86` unless noted):

| Where | What |
|---|---|
| `<lib>/java/dex/art/natives/` | `libjavacore libnativehelper libopenjdk libopenjdkjvm libwolfssljni` (`lib64/*.so`): JNI libraries beside the Java code |
| `<lib>/art/` | `libandroidfw libart libart-compiler libart-dexlayout libartbase libartpalette libbacktrace libbase libcutils libdexfile liblog libnativebridge libprofile libsigchain libunwind libutils libziparchive`: no stable ABI, hence a folder of their own |
| `<bin>/` | `dex2oat`, and `dalvikvm` or `dalvikvm64`, each when it is a real file: one can be a link to the other |
| `<lib>/java/dex/art/` | the ten boot jars (`framework/*-hostdex.jar`) |
| `<lib>/java/` | the undexed `classes.jar` of `core-all-hostdex`, `core-junit-hostdex` and `junit-runner-hostdex` (`out/host/common/obj/JAVA_LIBRARIES/<module>_intermediates/`), as `core-all_classes.jar`, `core-junit_classes.jar`, `junit-runner_classes.jar`: `dine-atl` compiles against them |
| `<include>/androidfw/` | `androidfw_c_api.h` |
| `<include>/android/` | from `libandroidfw/include/android/`: `asset_manager.h asset_manager_jni.h configuration.h looper.h sensor.h trace.h`, not executable |
| `<include>/android-base/` | `libbase/include/android-base/off64_t.h` |
| `<include>/` | `art/runtime/art_embedder.h` |
| `<lib>/pkgconfig/` | `art-standalone.pc` |

- **`install-ios` puts**: all archives into `<lib>`; `jni.h` (`libnativehelper/include/nativehelper/`) and
  `art_embedder.h` into `<include>`; `androidfw_c_api.h` into `<include>/androidfw`; the boot jars of the Linux build into
  `<prefix>/share/art`, but the three that are for tests only (`core-junit`, `hamcrest`, `junit-runner`) into
  `<prefix>/share/art-junit`, and none of the three may stay in `share/art` from an older install. The archives are in
  `out/host/darwin-x86/obj`: under `lib/`, `libart libartbase libdexfile libprofile libartpalette libsigchain libopenjdkjvm
  libnativebridge libnativehelper libziparchive libbase liblog libbacktrace libjavacore libopenjdk libandroidfw libutils
  libcutils libwolfssljni`; under `STATIC_LIBRARIES/<name>_intermediates/`, `libelffile` and `libfdlibm`.
- **Later.** :=GPL-parallel::P9=: replaces wolfSSL by Conscrypt, so keep the lists easy to change: each name once.
- **Check.** Build and install into an empty prefix, and compare the list of files with the tables. The integrator compares
  the two builds' files.

## `art-standalone.pc.in`

- **What.** The template of the pkg-config module `art-standalone`, which `dine-atl/meson.build` asks for. The makefile fills in
  prefix, library folder, include folder and version.
- **Contract.** The linker flags find the libraries in `<lib>/art` and link `art`, `nativebridge` and `androidfw`; the compiler flags
  add `<include>` and `<include>/androidfw`. `dine-atl` reads the variables `prefix` and `libdir`: `grep` for
  `art.get_variable` in its `meson.build` to see which.

## `.gitlab-ci.yml`

A job of another project's server. We have no GitLab: the file goes, without a replacement. Nothing in our repos reads it.
