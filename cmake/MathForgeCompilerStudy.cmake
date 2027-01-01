# Only the local benchmark module and its precision object get study options.
set(MATHFORGE_BENCH_INLINE off CACHE STRING "Normalization helper study: off/default/noinline/forced")
set_property(CACHE MATHFORGE_BENCH_INLINE PROPERTY STRINGS off default noinline forced)

set(MATHFORGE_BENCH_ALGORITHM "" CACHE STRING "Private ECEF inlining study target")
set_property(CACHE MATHFORGE_BENCH_ALGORITHM PROPERTY STRINGS "" geodetic_to_ecef normalized_geodetic wrap_signed)
set(MATHFORGE_BENCH_ALGORITHM_INLINE default CACHE STRING "Inlining of the selected ECEF algorithm")
set_property(CACHE MATHFORGE_BENCH_ALGORITHM_INLINE PROPERTY STRINGS default noinline forced)

set(MathForge_ECEF_TARGETS geodetic_to_ecef normalized_geodetic wrap_signed)
foreach(name IN LISTS MathForge_ECEF_TARGETS)
    string(TOUPPER "MATHFORGE_BENCH_INLINE_${name}" option_name)
    set(${option_name} "" CACHE STRING "Combined ECEF study control for ${name}")
    set_property(CACHE ${option_name} PROPERTY STRINGS "" default noinline forced)
endforeach()

function(mathforge_inline_remarks target)
    if(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
        target_compile_options(${target} PRIVATE -fopt-info-inline-optimized-missed
            -fopt-info-vec-optimized -fopt-info-vec-missed)
    else()
        foreach(kind Rpass Rpass-missed Rpass-analysis)
            target_compile_options(${target} PRIVATE "-${kind}=inline|loop-vectorize|slp-vectorizer")
        endforeach()
    endif()
endfunction()

function(mathforge_compiler_study)
    set(combined OFF)
    foreach(name IN LISTS MathForge_ECEF_TARGETS)
        string(TOUPPER "MATHFORGE_BENCH_INLINE_${name}" option_name)
        set(control "${${option_name}}")
        if(control STREQUAL "")
            set(control default)
        elseif(control MATCHES "^(default|noinline|forced)$")
            set(combined ON)
        else()
            message(FATAL_ERROR "Invalid ${option_name}: ${control}")
        endif()
        if(control STREQUAL "forced" AND NOT CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
            message(FATAL_ERROR "Forced cross-unit algorithm studies require Clang")
        endif()
        list(APPEND controls "${control}")
        list(APPEND definitions "MF_ALGORITHM_${name}=${control}")
    endforeach()
    if(combined AND (NOT MATHFORGE_BENCH_ALGORITHM STREQUAL "" OR MATHFORGE_BENCH_LTO STREQUAL ""))
        message(FATAL_ERROR "Combined controls require explicit LTO mode and no single algorithm selector")
    endif()
    if(MATHFORGE_BENCH_ALGORITHM STREQUAL "" AND NOT MATHFORGE_BENCH_ALGORITHM_INLINE STREQUAL "default")
        message(FATAL_ERROR "Algorithm inlining requires MATHFORGE_BENCH_ALGORITHM")
    endif()
    if(MATHFORGE_BENCH_INLINE STREQUAL "off")
        if(NOT MATHFORGE_BENCH_LTO STREQUAL "" OR NOT MATHFORGE_BENCH_ALGORITHM STREQUAL "")
            message(FATAL_ERROR "Explicit LTO studies require MATHFORGE_BENCH_INLINE=default, noinline or forced")
        endif()
        return()
    endif()
    if(NOT MATHFORGE_BENCH_INLINE MATCHES "^(default|noinline|forced)$" OR
       NOT TARGET mathforge_bench OR NOT MATHFORGE_PLATFORM STREQUAL "ON" OR
       NOT MATHFORGE_PROFILE MATCHES "^(portable|auto-vectorized)$" OR
       NOT CMAKE_CXX_COMPILER_ID MATCHES "^(GNU|Clang|AppleClang)$" OR MSVC OR
       CMAKE_CROSSCOMPILING OR NOT UNIX OR NOT CMAKE_BUILD_TYPE STREQUAL "Release")
        message(FATAL_ERROR "Compiler study requires native UNIX Release benchmarks, GCC/Clang, Forge Platform ON and portable/auto-vectorized")
    endif()
    if(NOT CMAKE_OBJDUMP)
        find_program(CMAKE_OBJDUMP NAMES llvm-objdump objdump REQUIRED)
    endif()
    string(TOUPPER "${MATHFORGE_BENCH_INLINE}" mode)
    target_compile_definitions(mathforge_precision PRIVATE "MF_STUDY_${mode}=1")
    mathforge_inline_remarks(mathforge_precision)
    if(combined)
        list(JOIN controls "," control_list)
        set(algorithm_metadata "algorithm_controls=${control_list}\n")
        target_compile_definitions(mathforge_bench PRIVATE ${definitions})
        # Preserve inline call chains in the linked image for addr2line.
        target_compile_options(mathforge_bench PRIVATE -g)
    elseif(NOT MATHFORGE_BENCH_ALGORITHM STREQUAL "")
        if(MATHFORGE_BENCH_LTO STREQUAL "" OR
           NOT MATHFORGE_BENCH_ALGORITHM MATCHES "^(geodetic_to_ecef|normalized_geodetic|wrap_signed)$" OR
           NOT MATHFORGE_BENCH_ALGORITHM_INLINE MATCHES "^(default|noinline|forced)$")
            message(FATAL_ERROR "Select one ECEF algorithm, a valid inlining mode and an explicit LTO mode")
        endif()
        if(MATHFORGE_BENCH_ALGORITHM_INLINE STREQUAL "forced" AND NOT CMAKE_CXX_COMPILER_ID STREQUAL "Clang")
            message(FATAL_ERROR "Forced cross-unit algorithm studies require Clang")
        endif()
        string(TOUPPER "${MATHFORGE_BENCH_ALGORITHM_INLINE}" algorithm_mode)
        target_compile_definitions(mathforge_bench PRIVATE
            "MF_ALGORITHM_TARGET_${MATHFORGE_BENCH_ALGORITHM}=1" "MF_ALGORITHM_${algorithm_mode}=1")
        set(algorithm_metadata "algorithm=${MATHFORGE_BENCH_ALGORITHM}\nalgorithm_inline=${MATHFORGE_BENCH_ALGORITHM_INLINE}\n")
    endif()
    if(combined OR NOT MATHFORGE_BENCH_ALGORITHM STREQUAL "")
        target_compile_options(mathforge_bench PRIVATE -include "${PROJECT_SOURCE_DIR}/benchmarks/algorithm_inline.hpp")
        mathforge_inline_remarks(mathforge_bench)
    endif()
    if(MATHFORGE_PROFILE STREQUAL "portable")
        set(level O2)
    else()
        set(level O3)
    endif()
    if(NOT MATHFORGE_BENCH_LTO STREQUAL "")
        mathforge_lto_study("${level}")
        set(lto_metadata "lto=${MATHFORGE_BENCH_LTO}\n")
    endif()
    file(GLOB_RECURSE inputs CONFIGURE_DEPENDS RELATIVE "${PROJECT_SOURCE_DIR}"
        "include/*.hpp" "src/*.cpp" "src/*.hpp" "benchmarks/*.cpp" "benchmarks/*.hpp"
        "cmake/*.cmake")
    list(APPEND inputs CMakeLists.txt)
    foreach(input IN LISTS inputs)
        set_property(DIRECTORY APPEND PROPERTY CMAKE_CONFIGURE_DEPENDS "${PROJECT_SOURCE_DIR}/${input}")
        file(SHA256 "${PROJECT_SOURCE_DIR}/${input}" hash)
        string(APPEND manifest "${input}=${hash}
")
    endforeach()
    string(SHA256 sources "${manifest}")
    file(SHA256 "${CMAKE_CXX_COMPILER}" compiler_hash)
    file(GENERATE OUTPUT "${CMAKE_CURRENT_BINARY_DIR}/compiler-study.txt" CONTENT
"${lto_metadata}${algorithm_metadata}inline=${MATHFORGE_BENCH_INLINE}
level=${level}
sources_sha256=${sources}
compiler_path=${CMAKE_CXX_COMPILER}
compiler_sha256=${compiler_hash}
cmake=${CMAKE_VERSION}
generator=${CMAKE_GENERATOR}
objdump=${CMAKE_OBJDUMP}
")
    add_custom_command(TARGET mathforge_bench POST_BUILD
        COMMAND "${CMAKE_COMMAND}" "-DTOOL=${CMAKE_OBJDUMP}" "-DMODULE=$<TARGET_FILE:mathforge_bench>"
            -P "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/MathForgeDisassemble.cmake"
        VERBATIM)
endfunction()
