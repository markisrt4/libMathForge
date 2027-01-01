cmake_minimum_required(VERSION 3.22)
project(MathForge VERSION 0.4.0 LANGUAGES CXX)
if(DEFINED SKBUILD_PROJECT_VERSION AND NOT SKBUILD_PROJECT_VERSION STREQUAL PROJECT_VERSION)
    message(FATAL_ERROR "Wheel version ${SKBUILD_PROJECT_VERSION} differs from MathForge ${PROJECT_VERSION}")
endif()
include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
include(CTest)
option(MATHFORGE_BUILD_PYTHON "Build optional Python bindings" OFF)

add_library(mathforge_core STATIC src/core/version.cpp src/core/angles.cpp src/core/interpolation.cpp)
add_library(MathForge::Core ALIAS mathforge_core)
set_source_files_properties(src/core/version.cpp PROPERTIES
    COMPILE_DEFINITIONS "MATHFORGE_VERSION_STRING=\"${PROJECT_VERSION}\"")
set_target_properties(mathforge_core PROPERTIES EXPORT_NAME Core POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_compile_features(mathforge_core PUBLIC cxx_std_20)
target_include_directories(mathforge_core PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>)
add_library(mathforge_geometry STATIC src/geometry/quaternion.cpp)
add_library(MathForge::Geometry ALIAS mathforge_geometry)
set_target_properties(mathforge_geometry PROPERTIES EXPORT_NAME Geometry POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_link_libraries(mathforge_geometry PUBLIC mathforge_core)

add_library(mathforge_geodesy STATIC src/geodesy/spherical.cpp src/geodesy/reference_frames.cpp src/geodesy/bounds.cpp
    src/geodesy/mercator.cpp src/geodesy/segment.cpp)
add_library(MathForge::Geodesy ALIAS mathforge_geodesy)
set_target_properties(mathforge_geodesy PROPERTIES EXPORT_NAME Geodesy POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_link_libraries(mathforge_geodesy PUBLIC mathforge_geometry)

add_library(mathforge_kinematics STATIC src/kinematics/angular_motion.cpp)
add_library(MathForge::Kinematics ALIAS mathforge_kinematics)
set_target_properties(mathforge_kinematics PROPERTIES EXPORT_NAME Kinematics POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_link_libraries(mathforge_kinematics PUBLIC mathforge_geometry)

add_library(mathforge_statistics STATIC src/statistics/covariance3.cpp src/statistics/uncertainty.cpp
    src/statistics/descriptive.cpp src/statistics/finite_scan.cpp)
add_library(MathForge::Statistics ALIAS mathforge_statistics)
set_target_properties(mathforge_statistics PROPERTIES EXPORT_NAME Statistics POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_link_libraries(mathforge_statistics PUBLIC mathforge_geometry)

add_library(mathforge INTERFACE)
add_library(MathForge::MathForge ALIAS mathforge)
set_target_properties(mathforge PROPERTIES EXPORT_NAME MathForge)
target_link_libraries(mathforge INTERFACE mathforge_core mathforge_geometry mathforge_geodesy mathforge_kinematics mathforge_statistics)

option(MATHFORGE_BUILD_BENCHMARKS "Build the local native measurement module" OFF)
if(MATHFORGE_BUILD_BENCHMARKS)
    add_library(mathforge_precision OBJECT benchmarks/precision.cpp)
    add_library(mathforge_bench MODULE benchmarks/native.cpp $<TARGET_OBJECTS:mathforge_precision>)
    set_target_properties(mathforge_precision PROPERTIES POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
    target_compile_features(mathforge_precision PRIVATE cxx_std_20)
    if(MSVC)
        target_compile_options(mathforge_precision PRIVATE /fp:strict)
    elseif(CMAKE_CXX_COMPILER_ID MATCHES "^(GNU|Clang|AppleClang)$")
        target_compile_options(mathforge_precision PRIVATE -fno-fast-math -ffp-contract=off)
    endif()
endif()
include(cmake/MathForgeLTO.cmake)
include(cmake/MathForgeCompilerStudy.cmake)
include(cmake/MathForgeAcceleration.cmake)
mathforge_configure_acceleration(mathforge_core mathforge_geometry mathforge_geodesy
    mathforge_kinematics mathforge_statistics)

add_executable(mathforge_backend_report EXCLUDE_FROM_ALL src/statistics/backend_report.cpp)
target_link_libraries(mathforge_backend_report PRIVATE MathForge::Statistics)

if(MATHFORGE_BUILD_PYTHON)
    find_package(Python 3.12 REQUIRED COMPONENTS Interpreter Development.Module)
    set(PYBIND11_FINDPYTHON ON)
    find_package(pybind11 CONFIG REQUIRED)
    pybind11_add_module(_native src/bindings/python/module.cpp)
    target_link_libraries(_native PRIVATE MathForge::MathForge)
    install(TARGETS _native LIBRARY DESTINATION mathforge COMPONENT Python
        RUNTIME DESTINATION mathforge COMPONENT Python)
endif()

if(BUILD_TESTING)
    find_package(GTest CONFIG REQUIRED)
    add_executable(mathforge_core_test tests/unit/version_test.cpp tests/unit/core_math_test.cpp)
    target_compile_definitions(mathforge_core_test PRIVATE
        MATHFORGE_EXPECTED_VERSION="${PROJECT_VERSION}")
    target_link_libraries(mathforge_core_test PRIVATE MathForge::Core GTest::gtest_main)
    include(GoogleTest)
    gtest_discover_tests(mathforge_core_test)
    add_executable(mathforge_geometry_test tests/unit/geometry_test.cpp)
    target_link_libraries(mathforge_geometry_test PRIVATE MathForge::Geometry GTest::gtest_main)
    gtest_discover_tests(mathforge_geometry_test)
    add_executable(mathforge_geodesy_test tests/unit/geodesy_test.cpp tests/unit/bounds_test.cpp
        tests/unit/geospatial_test.cpp)
    target_link_libraries(mathforge_geodesy_test PRIVATE MathForge::Geodesy GTest::gtest_main)
    gtest_discover_tests(mathforge_geodesy_test)
    add_executable(mathforge_kinematics_test tests/unit/angular_motion_test.cpp)
    target_link_libraries(mathforge_kinematics_test PRIVATE MathForge::Kinematics GTest::gtest_main)
    gtest_discover_tests(mathforge_kinematics_test)
    add_executable(mathforge_statistics_test tests/unit/covariance_test.cpp tests/unit/descriptive_test.cpp
        tests/unit/scan_policy_test.cpp)
    target_include_directories(mathforge_statistics_test PRIVATE src/statistics)
    target_link_libraries(mathforge_statistics_test PRIVATE MathForge::Statistics GTest::gtest_main)
    gtest_discover_tests(mathforge_statistics_test)
endif()

install(TARGETS mathforge_core mathforge_geometry mathforge_geodesy mathforge_kinematics mathforge_statistics mathforge EXPORT MathForgeTargets
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR})
install(FILES LICENSE DESTINATION "${CMAKE_INSTALL_DATADIR}/licenses/MathForge")
install(DIRECTORY include/ DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
set(package_dir "${CMAKE_INSTALL_LIBDIR}/cmake/MathForge")
install(EXPORT MathForgeTargets NAMESPACE MathForge:: DESTINATION "${package_dir}")
configure_package_config_file(cmake/MathForgeConfig.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/MathForgeConfig.cmake"
    INSTALL_DESTINATION "${package_dir}")
write_basic_package_version_file("${CMAKE_CURRENT_BINARY_DIR}/MathForgeConfigVersion.cmake"
    VERSION ${PROJECT_VERSION} COMPATIBILITY SameMinorVersion)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/MathForgeConfig.cmake"
    "${CMAKE_CURRENT_BINARY_DIR}/MathForgeConfigVersion.cmake" DESTINATION "${package_dir}")

option(MATHFORGE_REQUIRE_COMPARATIVE_TESTS "Require comparative benchmark qualification" OFF)
if(MATHFORGE_REQUIRE_COMPARATIVE_TESTS)
    if(NOT MATHFORGE_BUILD_BENCHMARKS OR NOT BUILD_TESTING OR CMAKE_CROSSCOMPILING OR NOT UNIX)
        message(FATAL_ERROR "Comparative qualification requires native UNIX benchmark testing")
    endif()
    find_package(Python 3.10 REQUIRED COMPONENTS Interpreter)
    execute_process(COMMAND "${Python_EXECUTABLE}" -c
        "from importlib.metadata import version; import sys; sys.exit(version('forge-platform') != sys.argv[1])"
        "${MathForge_PLATFORM_VERSION}"
        RESULT_VARIABLE comparative_dependency OUTPUT_QUIET ERROR_QUIET)
    if(NOT "${comparative_dependency}" STREQUAL "0")
        message(FATAL_ERROR "Comparative qualification requires forge-platform==${MathForge_PLATFORM_VERSION} in ${Python_EXECUTABLE}")
    endif()
endif()
if(MATHFORGE_BUILD_BENCHMARKS)
    target_include_directories(mathforge_bench PRIVATE src/statistics)
    if(MATHFORGE_BENCH_LTO STREQUAL "")
        target_link_libraries(mathforge_bench PRIVATE MathForge::MathForge)
    else()
        # Identical direct objects in all three modes. Do not export IR archives
        # or propagate link flags to tests, installed libraries or bindings.
        foreach(lib mathforge_core mathforge_geometry mathforge_geodesy mathforge_kinematics mathforge_statistics)
            get_target_property(units ${lib} SOURCES)
            target_sources(mathforge_bench PRIVATE ${units})
        endforeach()
        target_include_directories(mathforge_bench PRIVATE include)
        target_compile_features(mathforge_bench PRIVATE cxx_std_20)
        set_property(TARGET mathforge_bench PROPERTY CXX_EXTENSIONS OFF)
    endif()
    set_target_properties(mathforge_bench PROPERTIES PREFIX "" EXPORT_COMPILE_COMMANDS ON)
    if(DEFINED MathForge_BENCH_IDENTITY)
        target_link_libraries(mathforge_precision PRIVATE ForgePlatform::CPU)
        target_compile_definitions(mathforge_precision PRIVATE MF_BENCH_CPU=1)
        target_link_libraries(mathforge_bench PRIVATE ForgePlatform::CPU)
        target_compile_definitions(mathforge_bench PRIVATE ${MathForge_BENCH_IDENTITY})
    endif()
    if(MathForge_NEEDS_HIGHWAY)
        target_link_libraries(mathforge_bench PRIVATE hwy::hwy)
        target_compile_definitions(mathforge_bench PRIVATE MATHFORGE_BENCH_HIGHWAY=1)
    endif()
    if(BUILD_TESTING AND NOT CMAKE_CROSSCOMPILING)
        find_package(Python 3.10 QUIET COMPONENTS Interpreter)
        if(Python_Interpreter_FOUND)
            add_test(NAME mathforge_benchmark_precision
                COMMAND "${Python_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/test_precision.py")
            add_test(NAME mathforge_benchmark_comparison
                COMMAND "${Python_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/test_compare.py")
            if(UNIX)
                add_test(NAME mathforge_benchmark_workers
                    COMMAND "${Python_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/test_worker.py"
                        "$<TARGET_FILE:mathforge_bench>")
                set_tests_properties(mathforge_benchmark_workers PROPERTIES TIMEOUT 120)
                add_test(NAME mathforge_benchmark_comparative
                    COMMAND "${Python_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/test_comparative.py")
                if(MATHFORGE_REQUIRE_COMPARATIVE_TESTS AND MATHFORGE_PLATFORM STREQUAL "ON")
                    add_test(NAME mathforge_benchmark_native_comparative
                        COMMAND "${Python_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/test_native_comparative.py"
                            "${CMAKE_CURRENT_SOURCE_DIR}" "${CMAKE_COMMAND}" "${CMAKE_CXX_COMPILER}"
                            "${ForgePlatform_DIR}")
                    set_tests_properties(mathforge_benchmark_native_comparative PROPERTIES TIMEOUT 600 RUN_SERIAL TRUE)
                endif()
                if(NOT MATHFORGE_REQUIRE_COMPARATIVE_TESTS)
                    set_tests_properties(mathforge_benchmark_comparative PROPERTIES SKIP_RETURN_CODE 77)
                endif()
            endif()
            add_test(NAME mathforge_benchmark_parity
                COMMAND "${Python_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/benchmarks/run.py"
                    "$<TARGET_FILE:mathforge_bench>" --check --all-targets --sizes 1 7 100 257)
        endif()
    endif()
endif()
mathforge_compiler_study()

