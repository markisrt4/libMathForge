cmake_minimum_required(VERSION 3.22)
project(MathForge VERSION 0.1.0 LANGUAGES CXX)
include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
include(CTest)

add_library(mathforge_core STATIC src/core/version.cpp src/core/angles.cpp src/core/interpolation.cpp)
add_library(MathForge::Core ALIAS mathforge_core)
set_target_properties(mathforge_core PROPERTIES EXPORT_NAME Core POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_compile_features(mathforge_core PUBLIC cxx_std_20)
target_include_directories(mathforge_core PUBLIC
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>)
add_library(mathforge_geometry STATIC src/geometry/quaternion.cpp)
add_library(MathForge::Geometry ALIAS mathforge_geometry)
set_target_properties(mathforge_geometry PROPERTIES EXPORT_NAME Geometry POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_link_libraries(mathforge_geometry PUBLIC mathforge_core)

add_library(mathforge_geodesy STATIC src/geodesy/spherical.cpp src/geodesy/reference_frames.cpp)
add_library(MathForge::Geodesy ALIAS mathforge_geodesy)
set_target_properties(mathforge_geodesy PROPERTIES EXPORT_NAME Geodesy POSITION_INDEPENDENT_CODE ON CXX_EXTENSIONS OFF)
target_link_libraries(mathforge_geodesy PUBLIC mathforge_geometry)

add_library(mathforge INTERFACE)
add_library(MathForge::MathForge ALIAS mathforge)
set_target_properties(mathforge PROPERTIES EXPORT_NAME MathForge)
target_link_libraries(mathforge INTERFACE mathforge_core mathforge_geometry mathforge_geodesy)

if(BUILD_TESTING)
    find_package(GTest CONFIG REQUIRED)
    add_executable(mathforge_core_test tests/unit/version_test.cpp tests/unit/core_math_test.cpp)
    target_link_libraries(mathforge_core_test PRIVATE MathForge::Core GTest::gtest_main)
    include(GoogleTest)
    gtest_discover_tests(mathforge_core_test)
    add_executable(mathforge_geometry_test tests/unit/geometry_test.cpp)
    target_link_libraries(mathforge_geometry_test PRIVATE MathForge::Geometry GTest::gtest_main)
    gtest_discover_tests(mathforge_geometry_test)
    add_executable(mathforge_geodesy_test tests/unit/geodesy_test.cpp)
    target_link_libraries(mathforge_geodesy_test PRIVATE MathForge::Geodesy GTest::gtest_main)
    gtest_discover_tests(mathforge_geodesy_test)
endif()

install(TARGETS mathforge_core mathforge_geometry mathforge_geodesy mathforge EXPORT MathForgeTargets
    ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR})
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
