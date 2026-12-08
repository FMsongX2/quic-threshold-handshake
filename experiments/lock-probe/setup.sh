#!/bin/sh
# Copies the FROST library at the version the harness uses into ./frost and
# applies frost-fine-grained.patch to it. Run from this directory; Go must
# be able to download the module.
set -eu
version=v0.0.0-20260616005703-316cadd937fd
module=github.com/bytemare/frost
source=$(go mod download -json "$module@$version" | sed -n 's/.*"Dir": "\(.*\)".*/\1/p')
[ -d "$source" ] || { echo "module directory not found" >&2; exit 1; }
rm -rf frost
cp -R "$source" frost
chmod -R u+w frost
patch -s -p1 -d frost < frost-fine-grained.patch
echo "patched copy of $module@$version is in ./frost"
