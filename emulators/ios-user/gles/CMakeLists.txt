# ios-user OpenGL ES host (standalone). Builds the `ios_user_gles` static library and its test.
#   cmake -S gles -B <build>/gles && cmake --build <build>/gles && <build>/gles/gles_test <out.png>
# The main ios-user build can add_subdirectory(gles) and link ios_user_gles (README "Hook-up").
cmake_minimum_required(VERSION 3.20)
project(ios_user_gles C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_C_EXTENSIONS ON)
set(CMAKE_CXX_STANDARD 20)

if(NOT APPLE)
  message(FATAL_ERROR "gles/ needs macOS (CGL)")
endif()

find_package(PkgConfig REQUIRED)
pkg_check_modules(GLIB REQUIRED IMPORTED_TARGET glib-2.0)
find_library(OPENGL_FW OpenGL REQUIRED)

add_library(ios_user_gles STATIC
  vendor/gles-host.c
  vendor/powervr/pvrtc.cpp
  src/gles_entry.c
  src/host.cpp)
# compat/ shadows the QEMU headers gles-host.c includes; vendor/ holds gles.h, gles-names.h, powervr/.
target_include_directories(ios_user_gles PRIVATE compat vendor src)
target_include_directories(ios_user_gles PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})
target_compile_definitions(ios_user_gles PRIVATE IOS_USER=1 GL_SILENCE_DEPRECATION=1)
# The vendored renderer is kept as close to upstream as possible: don't warn about its style.
set_source_files_properties(vendor/gles-host.c vendor/powervr/pvrtc.cpp PROPERTIES
  COMPILE_OPTIONS "-w")
target_link_libraries(ios_user_gles PUBLIC PkgConfig::GLIB ${OPENGL_FW})

option(IOS_USER_GLES_TESTS "Build gles/tests" ON)
if(IOS_USER_GLES_TESTS)
  add_executable(gles_test tests/gles_test.cpp)
  target_link_libraries(gles_test PRIVATE ios_user_gles z)
  target_include_directories(gles_test PRIVATE vendor compat)
endif()
