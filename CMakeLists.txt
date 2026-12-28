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
add_library(mathforge INTERFACE)
add_library(MathForge::MathForge ALIAS mathforge)
set_target_properties(mathforge PROPERTIES EXPORT_NAME MathForge)
target_link_libraries(mathforge INTERFACE mathforge_core)

if(BUILD_TESTING)
    find_package(GTest CONFIG REQUIRED)
    add_executable(mathforge_core_test tests/unit/version_test.cpp tests/unit/core_math_test.cpp)
    target_link_libraries(mathforge_core_test PRIVATE MathForge::Core GTest::gtest_main)
    include(GoogleTest)
    gtest_discover_tests(mathforge_core_test)
endif()

install(TARGETS mathforge_core mathforge EXPORT MathForgeTargets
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
