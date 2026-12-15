# computeum-ps2: headless ARMSX2/PCSX2 host for the Computeum desktop app (NFB1 over fd 3).
# Built through ARMSX2's out-of-tree frontend hook:
#   cmake -S external-sources/armsx2 -DEXTERNAL_FRONTEND_DIR=<this dir> ...  ;  ninja computeum-ps2
add_executable(computeum-ps2)

target_sources(computeum-ps2 PRIVATE
	Main.cpp
	Nfb.cpp
	Nfb.h
	Platform.h
)

if(APPLE)
	target_sources(computeum-ps2 PRIVATE PlatformDarwin.cpp)
	target_link_libraries(computeum-ps2 PRIVATE "-framework CoreFoundation")
else()
	target_sources(computeum-ps2 PRIVATE PlatformGeneric.cpp)
endif()

target_include_directories(computeum-ps2 PRIVATE
	"${CMAKE_BINARY_DIR}/common/include"
	"${CMAKE_SOURCE_DIR}/pcsx2"
)

target_link_libraries(computeum-ps2 PRIVATE
	PCSX2_FLAGS
	PCSX2
)

# Resources (GameDB, shaders, fonts) are looked up in <exe dir>/resources.
if(APPLE)
	# pcsx2_copy_runtime_resources only tags macOS bundle files, and the Metal renderer looks for
	# Metal23.metallib in the bundle or in EmuFolders::Resources. So build a plain resources/ dir:
	# symlinks to each entry of bin/resources plus our own compiled metallib (no bundle needed).
	get_property(CPS2_METAL_SHADERS GLOBAL PROPERTY PCSX2_METAL_SHADERS)
	set(CPS2_RES "${CMAKE_CURRENT_BINARY_DIR}/resources")
	set(CPS2_AIR)
	foreach(shader IN LISTS CPS2_METAL_SHADERS)
		set(air "${CMAKE_CURRENT_BINARY_DIR}/metal23/${shader}.air")
		get_filename_component(airdir "${air}" DIRECTORY)
		add_custom_command(OUTPUT "${air}"
			COMMAND ${CMAKE_COMMAND} -E make_directory "${airdir}"
			COMMAND xcrun metal -ffast-math -std=macos-metal2.3 -target air64-apple-macos11.0 -o "${air}"
				-c "${CMAKE_SOURCE_DIR}/pcsx2/${shader}"
			DEPENDS "${CMAKE_SOURCE_DIR}/pcsx2/${shader}"
				"${CMAKE_SOURCE_DIR}/pcsx2/GS/Renderers/Metal/GSMTLSharedHeader.h"
				"${CMAKE_SOURCE_DIR}/pcsx2/GS/Renderers/Metal/GSMTLShaderCommon.h")
		list(APPEND CPS2_AIR "${air}")
	endforeach()
	add_custom_command(OUTPUT "${CPS2_RES}/Metal23.metallib"
		COMMAND ${CMAKE_COMMAND} -E make_directory "${CPS2_RES}"
		COMMAND xcrun metallib -o "${CPS2_RES}/Metal23.metallib" ${CPS2_AIR}
		DEPENDS ${CPS2_AIR})
	file(GLOB CPS2_RES_ENTRIES LIST_DIRECTORIES true "${CMAKE_SOURCE_DIR}/bin/resources/*")
	set(CPS2_LINKS)
	foreach(entry IN LISTS CPS2_RES_ENTRIES)
		get_filename_component(name "${entry}" NAME)
		list(APPEND CPS2_LINKS COMMAND ${CMAKE_COMMAND} -E create_symlink "${entry}" "${CPS2_RES}/${name}")
	endforeach()
	add_custom_target(computeum-ps2-resources ALL
		COMMAND ${CMAKE_COMMAND} -E make_directory "${CPS2_RES}"
		${CPS2_LINKS}
		DEPENDS "${CPS2_RES}/Metal23.metallib")
	add_dependencies(computeum-ps2 computeum-ps2-resources)
else()
	pcsx2_copy_runtime_resources(computeum-ps2)
endif()
