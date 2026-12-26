#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
d=$(mktemp -d)
trap 'rm -rf "$d"' EXIT
java -m jdk.compiler/com.sun.tools.javac.Main -d "$d" Probe.java Inventory.java Reference.java ModuleInfo.java CheckedExport.java tests/InventoryTest.java tests/ExportTest.java
java -cp "$d" studio.varden.diagnostics.InventoryTest "$d/empty" "$@"
java -cp "$d" studio.varden.diagnostics.ExportTest "$d/empty"
