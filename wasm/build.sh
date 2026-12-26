#!/bin/bash

set -e

echo "Building WASM module..."

# Install wasm-pack if not present
if ! command -v wasm-pack &> /dev/null; then
    echo "Installing wasm-pack..."
    curl https://rustwasm.github.io/wasm-pack/installer/init.sh -sSf | sh
fi

# Build the WASM module
cd wasm
wasm-pack build --target web --release

# Copy to frontend public directory
echo "Copying WASM artifacts to frontend..."
mkdir -p ../frontend/public/wasm
cp pkg/stock_wasm_bg.wasm ../frontend/public/wasm/
cp pkg/stock_wasm.js ../frontend/public/wasm/

echo "WASM build completed successfully!"