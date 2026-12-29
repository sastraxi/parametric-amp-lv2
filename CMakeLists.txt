cmake_minimum_required(VERSION 3.10)

project(ParametricAmpLv2 VERSION 0.1.0)

set(CMAKE_MODULE_PATH "${CMAKE_SOURCE_DIR}/cmake")
set(LIB_INSTALL_DIR ${CMAKE_INSTALL_PREFIX}/lib CACHE PATH "The library install dir (default: lib)")

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED OFF)
set(CMAKE_CXX_EXTENSIONS OFF)

# Other NAM plugins in the same host carry the same library. Anything exported here can be merged
# with their copy when both are loaded, which aborts the host.
set(CMAKE_CXX_VISIBILITY_PRESET hidden)
set(CMAKE_VISIBILITY_INLINES_HIDDEN ON)

if (CMAKE_SYSTEM_NAME STREQUAL "Darwin")
	include_directories(SYSTEM /usr/local/include)
elseif (CMAKE_SYSTEM_NAME STREQUAL "Linux")
	link_libraries( "$<$<AND:$<CXX_COMPILER_ID:GNU>,$<VERSION_LESS:$<CXX_COMPILER_VERSION>,9.0>>:-lstdc++fs>" )
elseif (CMAKE_SYSTEM_NAME STREQUAL "Windows")
	add_compile_definitions(NOMINMAX WIN32_LEAN_AND_MEAN)
else()
	message(FATAL_ERROR "Unrecognized Platform!")
endif()

# Saved pedalboards refer to this ID: never change it after a release.
set(NAM_LV2_ID https://github.com/TreeFallSound/parametric-amp-lv2)
add_compile_definitions(PLUGIN_URI="${NAM_LV2_ID}")

add_subdirectory(src)


# create parametric_amp.lv2
add_custom_target(copy_binaries ALL
	${CMAKE_COMMAND} -E copy "$<TARGET_FILE:parametric_amp>" parametric_amp.lv2/
	DEPENDS parametric_amp
)

file(COPY resources/modgui DESTINATION parametric_amp.lv2)

configure_file(resources/modgui.ttl.in parametric_amp.lv2/modgui.ttl)
configure_file(resources/manifest.ttl.in parametric_amp.lv2/manifest.ttl)
configure_file(resources/parametric_amp.ttl.in parametric_amp.lv2/parametric_amp.ttl)

install (DIRECTORY ${CMAKE_BINARY_DIR}/parametric_amp.lv2
       DESTINATION ${LIB_INSTALL_DIR}/lv2
)

set(CPACK_GENERATOR "DEB")
set(CPACK_DEBIAN_PACKAGE_MAINTAINER "TreeFallSound")
set(CPACK_PACKAGE_VENDOR "TreeFallSound")
set(CPACK_PACKAGE_DESCRIPTION "LV2 plugin that plays parametric NAM models")
set(CPACK_PACKAGE_DESCRIPTION_SUMMARY "Parametric Amp LV2 plugin")
set(CPACK_DEBIAN_PACKAGE_SECTION sound)
set(CPACK_DEBIAN_PACKAGE_SHLIBDEPS ON)
set(CPACK_DEBIAN_PACKAGE_CONTROL_STRICT_PERMISSION TRUE)
set(CPACK_PACKAGING_INSTALL_PREFIX /usr)
set(CPACK_PROJECT_NAME ${PROJECT_NAME})
set(CPACK_PROJECT_VERSION ${PROJECT_VERSION})
set(CPACK_DEBIAN_FILE_NAME DEB-DEFAULT)
set (CPACK_STRIP_FILES ON)

include(CPack)
