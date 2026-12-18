cmake_minimum_required(VERSION 3.20.0)

# nRF7002 EB II Wi-Fi shield on the DK's P1 header (built in, so a plain
# `make build` works). With sysbuild this also reaches the app image.
set(SHIELD nrf7002eb2)

# Wi-Fi credentials live in wifi.conf (git-ignored), see wifi.conf.example
if(EXISTS ${CMAKE_CURRENT_LIST_DIR}/wifi.conf)
  list(APPEND EXTRA_CONF_FILE ${CMAKE_CURRENT_LIST_DIR}/wifi.conf)
endif()

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(basak_plant_world_wifi)

target_sources(app PRIVATE
  src/main.c
  src/wifi.c
  src/wallclock.c
  src/mqtt_pub.c
  src/light.c
  src/moisture.c
  src/ota.c
)

# MQTT broker trust anchor (DER, public root CA), compiled in as a byte array
generate_inc_file_for_target(app certs/amazon_root_ca1.der
  ${ZEPHYR_BINARY_DIR}/include/generated/mqtt_ca.der.inc)
