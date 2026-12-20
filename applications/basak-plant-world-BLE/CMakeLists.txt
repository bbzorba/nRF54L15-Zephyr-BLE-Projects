cmake_minimum_required(VERSION 3.20.0)

# BLE pairing passkey lives in passkey.conf (git-ignored), see passkey.conf.example
if(EXISTS ${CMAKE_CURRENT_LIST_DIR}/passkey.conf)
  list(APPEND EXTRA_CONF_FILE ${CMAKE_CURRENT_LIST_DIR}/passkey.conf)
endif()

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(basak_plant_world)

target_sources(app PRIVATE src/main.c src/living_room_svc.c src/light.c src/moisture.c src/gas.c src/gas_logic.c src/ota.c)
