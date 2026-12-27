cmake_minimum_required(VERSION 3.20)
project(winmm_shim LANGUAGES CXX)

# Builds WINMM.dll exactly like:
#   g++ -shared -o WINMM.dll shim.cpp winmm.def -lws2_32 -liphlpapi
add_library(WINMM SHARED shim.cpp winmm.def)

# The shim uses C++20 designated initializers for the Win32 structs.
target_compile_features(WINMM PRIVATE cxx_std_20)
target_compile_options(WINMM PRIVATE -Wall -Wextra)

# Keeps the DLL self-contained: mspaint must not need libstdc++-6.dll or
# libgcc_s_seh-1.dll from the MSYS2 tree.
target_link_options(WINMM PRIVATE -static-libgcc -static-libstdc++)

target_link_libraries(WINMM PRIVATE ws2_32 iphlpapi)

# MinGW would otherwise name it libWINMM.dll.
set_target_properties(WINMM PROPERTIES
    PREFIX ""
    OUTPUT_NAME "WINMM"
    SUFFIX ".dll"
)
