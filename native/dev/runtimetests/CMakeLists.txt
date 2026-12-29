cmake_minimum_required(VERSION 3.24)
project(runtimetests CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# JNI libraries of dine-art's authored runtime tests and of the speed probe, linked into Dine. ART
# finds each through JEP 178's JNI_OnLoad_<lib> in the main image.
set(tests ${CMAKE_CURRENT_SOURCE_DIR}/../../../dine-art/tests/runtime/authored)
set(speed ${CMAKE_CURRENT_SOURCE_DIR}/../../../tests/probes/speed)
add_library(runtimetests STATIC
            ${tests}/dine-0002-jni-args/jni_args.cc
            ${tests}/dine-0023-same-code/same_code.cc
            ${tests}/dine-0062-released-pages/released_pages.cc
            ${speed}/natives.cc)
set_source_files_properties(${tests}/dine-0002-jni-args/jni_args.cc
                            PROPERTIES COMPILE_DEFINITIONS JNI_OnLoad=JNI_OnLoad_dinejniargs)
# app_stop_check.h and libbase aren't in the prefix
set(art ${CMAKE_CURRENT_SOURCE_DIR}/../../../dine-art)
# Each test that ends a run has embedder.cc in its library, so its symbols get the library's name.
function(stop_test lib source)
  add_library(${lib} OBJECT ${tests}/dine-0022-app-stop/embedder.cc ${tests}/${source})
  target_compile_definitions(${lib} PRIVATE JNI_OnLoad=JNI_OnLoad_${lib} gVm=gVm_${lib}
                             RegisterCases=RegisterCases_${lib})
  target_include_directories(${lib} PRIVATE ${tests}/dine-0022-app-stop ${art}/art/runtime
                             ${art}/libbase/include ${CMAKE_INSTALL_PREFIX}/include)
  target_sources(runtimetests PRIVATE $<TARGET_OBJECTS:${lib}>)
endfunction()
stop_test(appstop dine-0022-app-stop/app_stop.cc)
stop_test(appstopjuc dine-0036-app-stop-juc/juc.cc)
stop_test(apppools dine-0037-app-pools/pools.cc)
stop_test(defaultverifier dine-0018-default-verifier/default_verifier.cc)
stop_test(appstatics dine-0041-app-statics/app_statics.cc)
stop_test(appinfo dine-0044-app-info/app_info.cc)
stop_test(tls dine-0022-app-stop/no_cases.cc)
stop_test(providers dine-0022-app-stop/no_cases.cc)
stop_test(charsets dine-0022-app-stop/no_cases.cc)
stop_test(bundles dine-0022-app-stop/no_cases.cc)
stop_test(owned dine-0022-app-stop/no_cases.cc)
stop_test(filelocks dine-0022-app-stop/no_cases.cc)
stop_test(endedrun dine-0022-app-stop/no_cases.cc)
stop_test(initoverflow dine-0055-initializer-overflow/overflow.cc)
stop_test(unstarted dine-0061-unstarted-thread/unstarted.cc)
foreach(lib appservices applogging)
  stop_test(${lib} dine-0033-app-exit/cases.cc)
  target_sources(${lib} PRIVATE ${tests}/dine-0033-app-exit/hooks.cc)
  target_compile_definitions(${lib} PRIVATE RegisterHooks=RegisterHooks_${lib})
endforeach()
stop_test(ownkill dine-0032-own-kill/own_kill.cc)
target_sources(ownkill PRIVATE ${tests}/dine-0033-app-exit/hooks.cc)
target_include_directories(ownkill PRIVATE ${tests}/dine-0033-app-exit)
add_library(staysrunnable OBJECT ${tests}/dine-0029-stays-runnable/stays_runnable.cc)
target_compile_definitions(staysrunnable PRIVATE JNI_OnLoad=JNI_OnLoad_staysrunnable)
target_include_directories(staysrunnable PRIVATE ${art}/art/runtime ${art}/libbase/include
                           ${CMAKE_INSTALL_PREFIX}/include)
target_sources(runtimetests PRIVATE $<TARGET_OBJECTS:staysrunnable>)
set_source_files_properties(${tests}/dine-0023-same-code/same_code.cc
                            PROPERTIES COMPILE_DEFINITIONS JNI_OnLoad=JNI_OnLoad_samecode
                            INCLUDE_DIRECTORIES ${art}/art/runtime)
set_source_files_properties(${tests}/dine-0062-released-pages/released_pages.cc
                            PROPERTIES COMPILE_DEFINITIONS JNI_OnLoad=JNI_OnLoad_releasedpages)
set_source_files_properties(${speed}/natives.cc PROPERTIES COMPILE_DEFINITIONS JNI_OnLoad=JNI_OnLoad_dinespeed)
# jni.h is installed into the prefix by `tools/dine ios build-art`.
target_include_directories(runtimetests PRIVATE ${CMAKE_INSTALL_PREFIX}/include)
install(TARGETS runtimetests ARCHIVE DESTINATION lib)
