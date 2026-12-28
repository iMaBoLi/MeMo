tinyasr native library (GPL-3.0-or-later, see LICENSE.tinyasr), built unmodified from
https://github.com/dkaraush/tinyasr at 39021c5372df3d311c9968583c60331e03ab097b:

    cargo rustc --release --lib --features c-api --crate-type cdylib --target <target>

Targets: x86_64-pc-windows-gnu (tinyasr.dll), x86_64-unknown-linux-gnu on Debian 11 (libtinyasr.so).
