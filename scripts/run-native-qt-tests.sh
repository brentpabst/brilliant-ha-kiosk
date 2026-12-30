#!/usr/bin/env bash
# Run the existing PyQt5 offscreen native harnesses (same modules as Integration CI).
set -euo pipefail
cd "$(dirname "$0")/.."

export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
export QT_QUICK_BACKEND="${QT_QUICK_BACKEND:-software}"
export QML_XHR_ALLOW_FILE_WRITE=1
export QML_XHR_ALLOW_FILE_READ=1
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp/ha-kiosk-qt-runtime}"
export QT_OPENGL="${QT_OPENGL:-software}"
export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
mkdir -p "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR" 2>/dev/null || true

if command -v apt-get >/dev/null 2>&1; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y --no-install-recommends \
    libpulse-mainloop-glib0 libasound2 libegl1 libglib2.0-0 libxkbcommon0 \
    libfontconfig1 libdbus-1-3 libxcb1 libx11-6 libxcb-cursor0 libxcb-xinerama0 \
    libqt5gui5 libqt5qml5 libqt5quick5 libqt5multimedia5 libqt5multimedia5-plugins \
    qml-module-qtquick2 qml-module-qtquick-controls2 qml-module-qtmultimedia
fi

python3 -m pip install -q -r requirements_test.txt PyQt5

python3 -m pytest -q \
  tests/test_kiosk_room_context.py::test_native_room_registry_reconnect \
  tests/test_kiosk_room_controls.py::test_native_room_controls \
  tests/test_kiosk_room_weather.py::test_native_room_weather \
  tests/test_kiosk_room_music.py::test_room_music_qt \
  tests/test_kiosk_doorbell_events.py::test_native_qt_popup_lifecycle \
  tests/test_kiosk_doorbell_events.py::test_native_qt_sensor_popup_person_before_motion_class \
  tests/test_kiosk_screensaver.py::test_native_screensaver_appearance_and_photo_lifecycle \
  tests/test_kiosk_room_main.py