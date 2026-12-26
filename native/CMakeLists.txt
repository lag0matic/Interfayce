cmake_minimum_required(VERSION 3.24)

file(READ "${CMAKE_CURRENT_SOURCE_DIR}/../VERSION" INTERFAYCE_PROJECT_VERSION)
string(STRIP "${INTERFAYCE_PROJECT_VERSION}" INTERFAYCE_PROJECT_VERSION)
project(InterfayceOverlay VERSION ${INTERFAYCE_PROJECT_VERSION} LANGUAGES CXX RC)

if(NOT WIN32)
    message(FATAL_ERROR "The first native Interfayce host targets Windows + SteamVR.")
endif()

include(FetchContent)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

set(INTERFAYCE_ICON "${CMAKE_CURRENT_SOURCE_DIR}/../assets/branding/interfayce.ico")
configure_file(src/interfayce.rc.in "${CMAKE_BINARY_DIR}/interfayce.rc" @ONLY)
FetchContent_Declare(
    openvr_sdk
    GIT_REPOSITORY https://github.com/ValveSoftware/openvr.git
    GIT_TAG v2.12.14
    GIT_SHALLOW TRUE
    SOURCE_SUBDIR intentionally-empty
)
FetchContent_MakeAvailable(openvr_sdk)

add_executable(InterfaycePanelPreview EXCLUDE_FROM_ALL tests/panel_preview.cpp src/overlay_renderer.cpp src/overlay_renderer_assistant.cpp)
add_executable(InterfayceAssistantLayoutTests tests/assistant_layout_tests.cpp)
target_include_directories(InterfayceAssistantLayoutTests PRIVATE src)
target_compile_features(InterfayceAssistantLayoutTests PRIVATE cxx_std_20)
target_compile_features(InterfaycePanelPreview PRIVATE cxx_std_20)
target_include_directories(InterfaycePanelPreview PRIVATE src "${openvr_sdk_SOURCE_DIR}/headers")
target_link_libraries(InterfaycePanelPreview PRIVATE d3d11 dxgi d2d1 dwrite windowscodecs ole32 shlwapi)

add_library(openvr_api SHARED IMPORTED GLOBAL)
set_target_properties(openvr_api PROPERTIES
    IMPORTED_IMPLIB "${openvr_sdk_SOURCE_DIR}/lib/win64/openvr_api.lib"
    IMPORTED_LOCATION "${openvr_sdk_SOURCE_DIR}/bin/win64/openvr_api.dll"
    INTERFACE_INCLUDE_DIRECTORIES "${openvr_sdk_SOURCE_DIR}/headers"
)

add_executable(InterfayceOverlay
    "${CMAKE_BINARY_DIR}/interfayce.rc"
    src/main.cpp
    src/performance_monitor.cpp
    src/local_service_client.cpp
    src/artwork_cache.cpp
    src/broadcast_controller.cpp
    src/desktop_capture.cpp
    src/desktop_surface_manager.cpp
    src/desktop_surface_registry.cpp
    src/keyboard_dictation.cpp
    src/desktop_input_router.cpp
    src/desktop_input_blocking.cpp
    src/overlay_renderer.cpp
    src/overlay_renderer_assistant.cpp
    src/tray_icon.cpp
)
add_library(interfayce_battery_estimator STATIC
    src/battery_estimator.cpp
)
target_compile_features(interfayce_battery_estimator PRIVATE cxx_std_20)
target_include_directories(interfayce_battery_estimator PUBLIC src)
target_compile_features(InterfayceOverlay PRIVATE cxx_std_20)
target_compile_definitions(InterfayceOverlay PRIVATE
    INTERFAYCE_VERSION="${PROJECT_VERSION}"
)
target_link_libraries(InterfayceOverlay PRIVATE interfayce_battery_estimator openvr_api d3d11 dxgi d2d1 dwrite dwmapi shell32 windowsapp windowscodecs ws2_32 crypt32 shlwapi)

add_executable(InterfayceBatteryEstimatorTests
    tests/battery_estimator_tests.cpp
)
add_executable(InterfayceDesktopCoordinatesTests tests/desktop_coordinates_tests.cpp)
add_executable(InterfayceDesktopInputTests tests/desktop_input_tests.cpp src/desktop_input_router.cpp)
add_executable(InterfayceDesktopInputBlockingTests tests/desktop_input_blocking_tests.cpp)
add_executable(InterfayceDesktopPrimaryGestureTests tests/desktop_primary_gesture_tests.cpp)
target_include_directories(InterfayceDesktopPrimaryGestureTests PRIVATE src "${openvr_sdk_SOURCE_DIR}/headers")
target_compile_features(InterfayceDesktopPrimaryGestureTests PRIVATE cxx_std_20)
target_include_directories(InterfayceDesktopInputBlockingTests PRIVATE src "${openvr_sdk_SOURCE_DIR}/headers")
target_compile_features(InterfayceDesktopInputBlockingTests PRIVATE cxx_std_20)
target_include_directories(InterfayceDesktopInputTests PRIVATE src "${openvr_sdk_SOURCE_DIR}/headers")
target_compile_features(InterfayceDesktopInputTests PRIVATE cxx_std_20)
target_link_libraries(InterfayceDesktopInputTests PRIVATE user32 dwmapi)
target_include_directories(InterfayceDesktopCoordinatesTests PRIVATE src)
target_compile_features(InterfayceDesktopCoordinatesTests PRIVATE cxx_std_20)
target_link_libraries(InterfayceDesktopCoordinatesTests PRIVATE user32)
target_compile_features(InterfayceBatteryEstimatorTests PRIVATE cxx_std_20)
target_link_libraries(InterfayceBatteryEstimatorTests PRIVATE interfayce_battery_estimator)
# The installed overlay is a background VR utility, so a normal launch must not
# allocate a console window. Keep main/mainCRTStartup so the existing command
# probes and argument handling continue to work unchanged.
set_target_properties(InterfayceOverlay PROPERTIES WIN32_EXECUTABLE TRUE)
target_link_options(InterfayceOverlay PRIVATE /ENTRY:mainCRTStartup)

add_library(interfayce_process_audio STATIC
    src/process_loopback_capture.cpp
    src/audio_endpoint_renderer.cpp
)
target_compile_features(interfayce_process_audio PRIVATE cxx_std_20)
target_link_libraries(interfayce_process_audio PUBLIC mmdevapi)

add_executable(InterfayceAudioEngine
    "${CMAKE_BINARY_DIR}/interfayce.rc"
    src/audio_engine_main.cpp
)
target_compile_features(InterfayceAudioEngine PRIVATE cxx_std_20)
target_link_libraries(InterfayceAudioEngine PRIVATE interfayce_process_audio)

set(INTERFAYCE_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin")
foreach(target InterfayceOverlay InterfayceAudioEngine)
    foreach(config DEBUG RELEASE RELWITHDEBINFO MINSIZEREL)
        set_target_properties(${target} PROPERTIES
            "RUNTIME_OUTPUT_DIRECTORY_${config}" "${INTERFAYCE_OUTPUT_DIRECTORY}"
        )
    endforeach()
endforeach()

configure_file(interfayce.vrmanifest.in interfayce.vrmanifest @ONLY)

add_custom_command(TARGET InterfayceOverlay POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${CMAKE_BINARY_DIR}/interfayce.vrmanifest"
        "$<TARGET_FILE_DIR:InterfayceOverlay>/interfayce.vrmanifest"
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${openvr_sdk_SOURCE_DIR}/bin/win64/openvr_api.dll"
        "$<TARGET_FILE_DIR:InterfayceOverlay>/openvr_api.dll"
    COMMAND ${CMAKE_COMMAND} -E copy_directory
        "${CMAKE_CURRENT_SOURCE_DIR}/../assets/steamvr"
        "$<TARGET_FILE_DIR:InterfayceOverlay>/assets/steamvr"
    COMMAND ${CMAKE_COMMAND} -E copy_directory
        "${CMAKE_CURRENT_SOURCE_DIR}/../assets/ui"
        "$<TARGET_FILE_DIR:InterfayceOverlay>/assets/ui"
)

add_executable(InterfayceArtworkCacheTests
    tests/artwork_cache_tests.cpp
    src/artwork_cache.cpp
)
target_include_directories(InterfayceArtworkCacheTests PRIVATE src)
target_compile_features(InterfayceArtworkCacheTests PRIVATE cxx_std_20)

add_executable(InterfayceDesktopClickTests tests/desktop_click_filter_tests.cpp)
target_include_directories(InterfayceDesktopClickTests PRIVATE src)
target_compile_features(InterfayceDesktopClickTests PRIVATE cxx_std_20)

add_executable(InterfaycePerformanceProbe tests/performance_probe.cpp src/performance_monitor.cpp)
target_include_directories(InterfaycePerformanceProbe PRIVATE src)
target_compile_features(InterfaycePerformanceProbe PRIVATE cxx_std_20)

add_executable(InterfayceKeyboardDictationTests tests/keyboard_dictation_tests.cpp src/keyboard_dictation.cpp)
target_include_directories(InterfayceKeyboardDictationTests PRIVATE src)
target_compile_features(InterfayceKeyboardDictationTests PRIVATE cxx_std_20)
target_link_libraries(InterfayceKeyboardDictationTests PRIVATE user32)

add_executable(InterfayceDragAccelerationTests tests/drag_acceleration_tests.cpp)
target_include_directories(InterfayceDragAccelerationTests PRIVATE src)
target_compile_features(InterfayceDragAccelerationTests PRIVATE cxx_std_20)

add_executable(InterfayceAsyncActionsTests tests/async_actions_tests.cpp)
target_include_directories(InterfayceAsyncActionsTests PRIVATE src)
target_compile_features(InterfayceAsyncActionsTests PRIVATE cxx_std_20)

add_library(interfayce_cleer_battery STATIC src/cleer_battery.cpp)
target_include_directories(interfayce_cleer_battery PUBLIC src)
target_compile_features(interfayce_cleer_battery PUBLIC cxx_std_20)
target_link_libraries(interfayce_cleer_battery PUBLIC setupapi windowsapp)
add_executable(InterfayceCleerBatteryProbe tests/cleer_battery_probe.cpp)
target_link_libraries(InterfayceCleerBatteryProbe PRIVATE interfayce_cleer_battery)
target_link_libraries(InterfayceOverlay PRIVATE interfayce_cleer_battery)
add_executable(InterfayceCleerBatteryTests tests/cleer_battery_tests.cpp)
target_link_libraries(InterfayceCleerBatteryTests PRIVATE interfayce_cleer_battery)

target_sources(InterfaycePanelPreview PRIVATE src/performance_monitor.cpp)
target_link_libraries(InterfaycePanelPreview PRIVATE interfayce_cleer_battery)

enable_testing()
add_executable(InterfayceBroadcastBufferTests tests/broadcast_buffer_tests.cpp)
target_include_directories(InterfayceBroadcastBufferTests PRIVATE src)
option(INTERFAYCE_DESKTOP_TESTS "Run tests requiring an interactive Windows desktop" OFF)
foreach(suite AssistantLayout ArtworkCache AsyncActions BatteryEstimator BroadcastBuffer CleerBattery
        DesktopClick DesktopInputBlocking DesktopPrimaryGesture DragAcceleration KeyboardDictation
        DesktopCoordinates DesktopInput)
    set(target Interfayce${suite}Tests)
    target_compile_options(${target} PRIVATE /UNDEBUG)
    if(INTERFAYCE_DESKTOP_TESTS OR NOT suite MATCHES "^(DesktopCoordinates|DesktopInput)$")
        add_test(NAME ${suite} COMMAND ${target})
    endif()
endforeach()
