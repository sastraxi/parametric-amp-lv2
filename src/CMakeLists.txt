if (MSVC)
	add_compile_options(
		"$<$<CONFIG:DEBUG>:/W4>"
		"$<$<CONFIG:RELEASE>:/O2>"
	)
else()
	add_compile_options(
		-Wall 
		# -Wpedantic -Wextra -Wstrict-aliasing -Wunreachable-code -Weffc++ -Wno-unused-parameter
		"$<$<CONFIG:DEBUG>:-Og;-ggdb>"
		"$<$<CONFIG:RELWITHDEBINFO>:-O3>"
		"$<$<CONFIG:RELEASE>:-O3>"
	)
endif()


if (CMAKE_SYSTEM_PROCESSOR MATCHES "(amd64)|(AMD64)|(x86_64)")
	option(USE_NATIVE_ARCH "Enable architecture-specific optimizations" OFF)

	if (USE_NATIVE_ARCH)
		if (CMAKE_CXX_COMPILER_ID STREQUAL "MSVC")
			add_compile_options(/arch:AVX2 /fp:fast)
			message(STATUS "Enabling /arch:AVX2")		 
		else()
			add_compile_options(-march=x86-64-v3)
			message(STATUS "Enabling -march=x86-64-v3")
		endif()
	else()
		set(MULTIFRAME_8X8_CONVOLUTION OFF CACHE BOOL "0" FORCE) 
	endif (USE_NATIVE_ARCH)
endif ()

# The plugin computes new weights on the worker thread, which needs this engine option.
set(PNAM_PRECOMPUTED_CONDITIONING ON CACHE BOOL "" FORCE)
set(BUILD_PNAM_TESTS OFF CACHE BOOL "")
add_subdirectory(../deps/NeuralAudio NeuralAudio)

set(SOURCES nam_lv2.cpp
	nam_plugin.cpp
	nam_plugin.h)

set(NA_SOURCES ../deps/NeuralAudio/NeuralAudio/NeuralModel.h)

add_library(parametric_amp SHARED ${SOURCES} ${NA_SOURCES})

target_include_directories(parametric_amp PUBLIC ../deps/NeuralAudio)
target_include_directories(parametric_amp PUBLIC ../deps/lv2/include)
target_include_directories(parametric_amp PUBLIC ../deps/denormal)

target_link_libraries(parametric_amp PRIVATE NeuralAudio)

if (CMAKE_SYSTEM_NAME STREQUAL "Linux")
	target_link_options(parametric_amp PRIVATE "-Wl,--version-script=${CMAKE_CURRENT_SOURCE_DIR}/exports.map")
	set_property(TARGET parametric_amp APPEND PROPERTY LINK_DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/exports.map)
endif()

source_group(TREE ${CMAKE_CURRENT_SOURCE_DIR} FILES ${SOURCES})
source_group(NAM FILES ${NA_SOURCES})

option(DISABLE_DENORMALS "Disable floating point denormals" ON)

if (DISABLE_DENORMALS)
	add_definitions(-DDISABLE_DENORMALS)
endif (DISABLE_DENORMALS)

option(SMART_BYPASS_ENABLED "Enable auto-bypass on silence" OFF)

if (SMART_BYPASS_ENABLED)
	add_definitions(-DSMART_BYPASS_ENABLED)
	message(STATUS "Smart Bypass enabled")
else()
	message(STATUS "Smart Bypass NOT enabled")
endif (SMART_BYPASS_ENABLED)

set_target_properties(parametric_amp
	PROPERTIES
	CXX_VISIBILITY_PRESET hidden
	INTERPROCEDURAL_OPTIMIZATION TRUE
	PREFIX ""
)

# Platform

if (CMAKE_SYSTEM_NAME STREQUAL "Windows")
	target_compile_definitions(parametric_amp PRIVATE NOMINMAX WIN32_LEAN_AND_MEAN)
endif()

option(BUILD_ENGINE_BENCH "Build tests/engine_bench.cpp" OFF)

if (BUILD_ENGINE_BENCH)
	add_executable(engine_bench ../tests/engine_bench.cpp)
	target_include_directories(engine_bench PRIVATE ../deps/NeuralAudio ../deps/NeuralAudio/deps/json)
	target_link_libraries(engine_bench PRIVATE NeuralAudio)
endif()
