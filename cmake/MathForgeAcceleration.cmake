set(MATHFORGE_PROFILE portable CACHE STRING "Requested Forge Platform CPU profile")
set(MATHFORGE_PLATFORM AUTO CACHE STRING "Forge Platform SDK policy (AUTO, ON or OFF)")
set_property(CACHE MATHFORGE_PLATFORM PROPERTY STRINGS AUTO ON OFF)

function(mathforge_configure_acceleration)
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
        find_package(ForgePlatform 0.3 CONFIG QUIET COMPONENTS CPU)
        if(ForgePlatform_FOUND AND TARGET ForgePlatform::CPU AND
           ForgePlatform_PROFILE_VERSION STREQUAL "1" AND COMMAND forge_platform_cpu_profile_v1)
            set(provider "ForgePlatform-${ForgePlatform_VERSION}")
            set(effective "${MATHFORGE_PROFILE}")
        elseif(MATHFORGE_PLATFORM STREQUAL "ON")
            message(FATAL_ERROR "MathForge requires ForgePlatform 0.3 CPU with profile contract v1")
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
    if(effective MATCHES "^(runtime-dispatch|native-local)$")
        target_link_libraries(mathforge_core PRIVATE ForgePlatform::CPU)
        set(MathForge_NEEDS_CPU ON PARENT_SCOPE)
    endif()
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/mathforge-profile-$<CONFIG>.txt"
        CONTENT "requested=${MATHFORGE_PROFILE}
effective=${effective}
provider=${provider}
configuration=$<CONFIG>
compiler=${CMAKE_CXX_COMPILER_ID} ${CMAKE_CXX_COMPILER_VERSION}
compiler_target=${CMAKE_CXX_COMPILER_TARGET}
target=${CMAKE_SYSTEM_NAME}/${CMAKE_SYSTEM_PROCESSOR}
host=${CMAKE_HOST_SYSTEM_NAME}/${CMAKE_HOST_SYSTEM_PROCESSOR}
cross=${CMAKE_CROSSCOMPILING}
additional_remarks=${remarks}
variants=none
")
    message(STATUS "MathForge: requested=${MATHFORGE_PROFILE} effective=${effective} provider=${provider}")
endfunction()
