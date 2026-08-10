#!/usr/bin/env bash

# Exit on error
set -e

APP_NAME="unicodeSearch"
SOURCE_FILE="unicli.py"
INSTALL_DIR="$HOME/.local/bin"
TARGET_PATH="$INSTALL_DIR/$APP_NAME"

# 1. Check if unicli.py exists
if [ ! -f "$SOURCE_FILE" ]; then
    echo "Error: Could not find '$SOURCE_FILE' in the current directory."
    echo "Please run this script from the directory containing '$SOURCE_FILE'."
    exit 1
fi

# 2. Ensure target directory exists
mkdir -p "$INSTALL_DIR"

# 3. Create wrapper script pointing to unicli.py
cat << EOF > "$TARGET_PATH"
#!/usr/bin/env bash
python3 "$INSTALL_DIR/$SOURCE_FILE" "\$@"
EOF

# Copy unicli.py to the installation directory
cp "$SOURCE_FILE" "$INSTALL_DIR/$SOURCE_FILE"

# 4. Make executable
chmod +x "$TARGET_PATH"

# 5. Ensure ~/.local/bin is in PATH
SHELL_PROFILE="$HOME/.zshrc"
if [ ! -f "$SHELL_PROFILE" ]; then
    SHELL_PROFILE="$HOME/.bash_profile"
fi

if ! grep -q 'HOME/.local/bin' "$SHELL_PROFILE" 2>/dev/null; then
    echo '' >> "$SHELL_PROFILE"
    echo 'export PATH="$HOME/.local/bin:$PATH"' >> "$SHELL_PROFILE"
    echo "Added ~/.local/bin to $SHELL_PROFILE"
fi

echo "✔ Success! Connected '$SOURCE_FILE' to shortcut '$APP_NAME'."
echo ""
echo "Run this command to refresh your shell (or restart terminal):"
echo "  source $SHELL_PROFILE"
echo ""
echo "Then type: $APP_NAME"
