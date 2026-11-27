cmake_minimum_required(VERSION 3.20)
project(ios-user CXX C OBJCXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if (NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# dynarmic from external-sources (A32 frontend only for now; A64 later for arm64 iOS).
set(DYNARMIC_SRC "${CMAKE_CURRENT_SOURCE_DIR}/../../external-sources/dynarmic" CACHE PATH "dynarmic tree")
set(DYNARMIC_FRONTENDS "A32" CACHE STRING "" FORCE)
set(DYNARMIC_TESTS OFF CACHE BOOL "" FORCE)
set(DYNARMIC_WARNINGS_AS_ERRORS OFF CACHE BOOL "" FORCE)
set(DYNARMIC_USE_PRECOMPILED_HEADERS OFF CACHE BOOL "" FORCE)
add_subdirectory("${DYNARMIC_SRC}" dynarmic EXCLUDE_FROM_ALL)

add_executable(ios-user
    main.cpp
    profile/profile.cpp
    cpu/dynarmic_a32.cpp
    mem/guest_mem.cpp
    loader/macho.cpp
    kern/kernel.cpp
    kern/syscalls_ios4.cpp
    kern/bsd_file.cpp
    kern/bsd_misc.cpp
    kern/mach.cpp
    kern/host_vm.cpp
    kern/vfs.cpp
    kern/seed.cpp
    kern/bsd_extra.cpp
    kern/bsd_thread.cpp
    kern/bsd_kqueue.cpp
    kern/bsd_net.cpp
    kern/fd.cpp
    kern/proc.cpp
    kern/workq.cpp
    kern/sync.cpp
    kern/bootstrap.cpp
    kern/ipc/ipc.cpp
    kern/iokit/registry.cpp
    # networking (net/): en0 over host sockets, routing/kernel-event sockets, Wi-Fi
    net/net.cpp
    net/wifi.cpp
    net/prefs.cpp
    # display (gfx/, host/) and input (hid/)
    gfx/surface.cpp
    gfx/clcd.cpp
    gfx/coresurface.cpp
    gfx/register.cpp
    host/display.mm
    hid/event.cpp
    hid/queue.cpp
    hid/hid.cpp
    hid/register.cpp
)
target_include_directories(ios-user PRIVATE ${CMAKE_CURRENT_SOURCE_DIR})
target_link_libraries(ios-user PRIVATE dynarmic)
target_compile_options(ios-user PRIVATE -Wall -Wno-unused-parameter -Wno-unused-function)
set_source_files_properties(host/display.mm PROPERTIES COMPILE_OPTIONS "-fobjc-arc")
target_link_libraries(ios-user PRIVATE "-framework AppKit" "-framework QuartzCore" "-framework ImageIO"
                      "-framework CoreGraphics" "-framework UniformTypeIdentifiers")

# OpenGL ES host (gles/). GPL-2.0-or-later (QEMU-derived): linking it makes ios-user a GPL-2
# combined work. -DIOS_USER_GLES=OFF builds without it (software CoreAnimation only).
option(IOS_USER_GLES "Build the GL guest-service host (gles/, GPL-2)" ON)
if (IOS_USER_GLES)
    set(IOS_USER_GLES_TESTS OFF CACHE BOOL "" FORCE)
    add_subdirectory(gles)
    target_link_libraries(ios-user PRIVATE ios_user_gles)
    target_compile_definitions(ios-user PRIVATE IOS_USER_GLES=1)
endif()
