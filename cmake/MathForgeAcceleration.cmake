file(STRINGS "${CMAKE_CURRENT_LIST_DIR}/ForgePlatform.version" MathForge_PLATFORM_VERSION LIMIT_COUNT 1)
set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${CMAKE_CURRENT_LIST_DIR}/ForgePlatform.version")

set(MATHFORGE_PROFILE portable CACHE STRING "Requested Forge Platform CPU profile")
set(MATHFORGE_PLATFORM AUTO CACHE STRING "Forge Platform SDK policy (AUTO, ON or OFF)")
set_property(CACHE MATHFORGE_PLATFORM PROPERTY STRINGS AUTO ON OFF)

set(MATHFORGE_HIGHWAY AUTO CACHE STRING "Highway for dispatch profiles (AUTO, ON or OFF)")
set_property(CACHE MATHFORGE_HIGHWAY PROPERTY STRINGS AUTO ON OFF)

function(mathforge_configure_acceleration)
    if(NOT MATHFORGE_HIGHWAY MATCHES "^(AUTO|ON|OFF)$")
        message(FATAL_ERROR "Expected MATHFORGE_HIGHWAY=AUTO, ON or OFF")
    endif()
    set(profiles portable auto-vectorized runtime-dispatch native-local diagnostic)
    set_property(CACHE MATHFORGE_PROFILE PROPERTY STRINGS ${profiles})
    if(NOT MATHFORGE_PROFILE IN_LIST profiles)
        message(FATAL_ERROR "Unknown MATHFORGE_PROFILE: ${MATHFORGE_PROFILE}")
    endif()
    if(NOT MATHFORGE_PLATFORM MATCHES "^(AUTO|ON|OFF)$")
        message(FATAL_ERROR "Expected MATHFORGE_PLATFORM=AUTO, ON or OFF")
    endif()

    # Keep ordinary Debug builds independent of installed SDKs and their -O2.
    set(effective portable)
    set(provider standalone)
    set(MathForge_NEEDS_CPU OFF PARENT_SCOPE)
    if(MATHFORGE_PLATFORM STREQUAL "ON" OR
       (MATHFORGE_PLATFORM STREQUAL "AUTO" AND NOT MATHFORGE_PROFILE STREQUAL "portable"))
        find_package(ForgePlatform ${MathForge_PLATFORM_VERSION} CONFIG QUIET COMPONENTS CPU)
        if(ForgePlatform_FOUND AND TARGET ForgePlatform::CPU AND
           ForgePlatform_PROFILE_VERSION STREQUAL "1" AND COMMAND forge_platform_cpu_profile_v1)
            set(provider "ForgePlatform-${ForgePlatform_VERSION}")
            set(effective "${MATHFORGE_PROFILE}")
        elseif(MATHFORGE_PLATFORM STREQUAL "ON")
            message(FATAL_ERROR "MathForge requires ForgePlatform ${MathForge_PLATFORM_VERSION} CPU with profile contract v1")
        endif()
    endif()

    if(NOT effective STREQUAL MATHFORGE_PROFILE)
        message(STATUS "MathForge: SDK disabled or unavailable, keeping portable baseline")
    endif()
    set(remarks none)
    if(effective MATCHES "^(auto-vectorized|diagnostic)$" AND NOT MSVC)
        # v1 diagnostic already requests successful loop transformations.
        if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
            set(remarks -fopt-info-vec-missed)
            if(effective STREQUAL "auto-vectorized")
                list(APPEND remarks -fopt-info-vec-optimized)
            endif()
        elseif(CMAKE_CXX_COMPILER_ID MATCHES "^(Clang|AppleClang)$")
            set(remarks -Rpass-missed=loop-vectorize|slp-vectorizer
                -Rpass-analysis=loop-vectorize|slp-vectorizer)
            # Clang accepts one regex per remark kind. Append after the SDK.
            list(APPEND remarks "-Rpass=loop-vectorize|slp-vectorizer")
        endif()
    endif()
    if(TARGET mathforge_precision)
        list(APPEND ARGN mathforge_precision)
        if(NOT MATHFORGE_BENCH_INLINE STREQUAL "off")
            list(APPEND ARGN mathforge_bench)
        endif()
    endif()
    foreach(target IN LISTS ARGN)
        set_property(TARGET ${target} PROPERTY EXPORT_COMPILE_COMMANDS ON)
        if(NOT provider STREQUAL "standalone")
            # Delegate native-local toolchain rejection and all optimization flags.
            forge_platform_cpu_profile_v1(${target} "${effective}")
            set_property(TARGET ${target} PROPERTY INTERPROCEDURAL_OPTIMIZATION OFF)
        endif()
        if(NOT remarks STREQUAL "none")
            target_compile_options(${target} PRIVATE ${remarks})
        endif()
    endforeach()
    set(backend portable)
    set(highway_version disabled)
    set(MathForge_NEEDS_HIGHWAY OFF PARENT_SCOPE)
    if(effective MATCHES "^(runtime-dispatch|native-local)$")
        target_link_libraries(mathforge_core PRIVATE ForgePlatform::CPU)
        set(MathForge_NEEDS_CPU ON PARENT_SCOPE)
        if(NOT MATHFORGE_HIGHWAY STREQUAL "OFF")
            find_package(hwy CONFIG QUIET)
            if(hwy_FOUND AND TARGET hwy::hwy)
                set(backend highway)
                if(hwy_VERSION)
                    set(highway_version "${hwy_VERSION}")
                else()
                    set(highway_version unknown)
                endif()
                set(MathForge_NEEDS_HIGHWAY ON PARENT_SCOPE)
                target_link_libraries(mathforge_statistics PRIVATE hwy::hwy ForgePlatform::CPU)
                target_compile_definitions(mathforge_statistics PRIVATE MATHFORGE_USE_HIGHWAY=1)
                # foreach_target.h re-includes this translation unit per target.
                target_include_directories(mathforge_statistics PRIVATE
                    "${CMAKE_CURRENT_SOURCE_DIR}/src/statistics")
                set_source_files_properties(src/statistics/finite_scan.cpp PROPERTIES
                    SKIP_UNITY_BUILD_INCLUSION ON SKIP_PRECOMPILE_HEADERS ON)
            endif()
        endif()
    endif()
    if(MATHFORGE_HIGHWAY STREQUAL "ON" AND NOT backend STREQUAL "highway")
        message(FATAL_ERROR "Highway requires an SDK dispatch profile and installed hwy::hwy")
    endif()
    set(scan_target "${CMAKE_SYSTEM_NAME}/${CMAKE_SYSTEM_PROCESSOR}")
    if(NOT provider STREQUAL "standalone")
        set(scan_build
            MATHFORGE_SCAN_COMPILER="${CMAKE_CXX_COMPILER_ID}"
            MATHFORGE_SCAN_COMPILER_VERSION="${CMAKE_CXX_COMPILER_VERSION}"
            MATHFORGE_SCAN_PROFILE="${effective}"
            MATHFORGE_SCAN_HIGHWAY_VERSION="${highway_version}")
        if(backend STREQUAL "highway")
            target_compile_definitions(mathforge_statistics PRIVATE ${scan_build}
                MATHFORGE_SCAN_TARGET="${scan_target}"
                MATHFORGE_SCAN_CONFIGURATION="$<CONFIG>"
                MATHFORGE_SCAN_PROVIDER="${provider}")
        endif()
        set(MathForge_BENCH_IDENTITY "${scan_build}" PARENT_SCOPE)
    endif()
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/mathforge-profile-$<CONFIG>.txt"
        CONTENT "mathforge=${PROJECT_VERSION}
highway=${highway_version}
requested=${MATHFORGE_PROFILE}
effective=${effective}
provider=${provider}
configuration=$<CONFIG>
compiler=${CMAKE_CXX_COMPILER_ID} ${CMAKE_CXX_COMPILER_VERSION}
compiler_target=${CMAKE_CXX_COMPILER_TARGET}
target=${scan_target}
host=${CMAKE_HOST_SYSTEM_NAME}/${CMAKE_HOST_SYSTEM_PROCESSOR}
cross=${CMAKE_CROSSCOMPILING}
additional_remarks=${remarks}
backend=${backend}
forge_variants=none
")
    message(STATUS "MathForge: requested=${MATHFORGE_PROFILE} effective=${effective} provider=${provider} backend=${backend}")
endfunction()
