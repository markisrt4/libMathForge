#include "mathforge/core/version.hpp"
#include <gtest/gtest.h>

TEST(Version, NativeLibrary) { EXPECT_EQ(mathforge::version(), MATHFORGE_EXPECTED_VERSION); }
