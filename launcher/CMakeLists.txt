# SSHD Recomp : build natif Windows x64 (clang-cl, Ninja)
# Ne contient aucune donnée du jeu : les modules traduits (gen/) sont générés depuis le dump de l'utilisateur.
cmake_minimum_required(VERSION 3.25)
project(sshd_recomp LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")

set(RECOMPIA_DIR "<RECOMPIA>" CACHE PATH "Checkout de Recompia (nxrecomp + nxrt)")
set(SSHD_GEN_DIR "<WORK>/gen" CACHE PATH "Sortie de nxrecomp lift (un dossier par module)")

# Runtime nxrt (sans le jeu de Recompia, sans outils de test)
set(NXRT_BUILD_GAMES OFF CACHE BOOL "" FORCE)
set(NXRT_TESTTOOLS OFF CACHE BOOL "" FORCE)
set(NXRT_UPSCALER_DLSS OFF CACHE BOOL "" FORCE)
set(NXRT_UPSCALER_FSR3 OFF CACHE BOOL "" FORCE)
set(NXRT_RECOMP_INCLUDE "${RECOMPIA_DIR}/recomp/include" CACHE PATH "" FORCE)
add_subdirectory("${RECOMPIA_DIR}/runtime" nxrt)

# Une bibliothèque statique par module traduit, avec les options de nxrecomp/compile_flags.py
set(SSHD_LIFT_FLAGS /O1 /w /EHs-c- /GR- -fno-strict-aliasing -ffp-contract=off -mcx16)
set(SSHD_MODULE_LIBS)
foreach(mod main sdk subsdk0 subsdk1 rtld)
    file(GLOB _src CONFIGURE_DEPENDS "${SSHD_GEN_DIR}/${mod}/*.cpp")
    if(NOT _src)
 message(FATAL_ERROR "aucun fichier traduit pour ${mod} dans ${SSHD_GEN_DIR}/${mod} : lancer lift_all.cmd")
    endif()
    add_library(sshd_${mod} STATIC ${_src})
    target_include_directories(sshd_${mod} PRIVATE "${RECOMPIA_DIR}/recomp/include" "${SSHD_GEN_DIR}/${mod}")
    target_compile_options(sshd_${mod} PRIVATE ${SSHD_LIFT_FLAGS})
    list(APPEND SSHD_MODULE_LIBS sshd_${mod})
endforeach()

add_executable(sshd src/sshd_main.cpp src/sshd_controls.cpp)
# sshd_controls.cpp lit play_types.h (touches par defaut du runtime)
set_source_files_properties(src/sshd_controls.cpp PROPERTIES INCLUDE_DIRECTORIES "${RECOMPIA_DIR}/runtime/include;${RECOMPIA_DIR}/runtime/src/gfx;${RECOMPIA_DIR}/runtime/src/gfx/play")
target_link_libraries(sshd PRIVATE ${SSHD_MODULE_LIBS} nxrt_gfx nxrt)
target_link_options(sshd PRIVATE /STACK:8388608 /MAP)
