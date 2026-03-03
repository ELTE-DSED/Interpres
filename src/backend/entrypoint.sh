#!/bin/sh
set -e

LANCEDB_PATH="${LANCEDB_PATH:-/app/lancedb}"

if [ -n "$LANCEDB_DOWNLOAD_URL" ]; then
    # Skip download if LANCEDB_PATH is a cloud URI
    if echo "$LANCEDB_PATH" | grep -q "^gs://\|^s3://"; then
        echo "LANCEDB_PATH is a cloud URI ($LANCEDB_PATH). Skipping local download."
    # Check if directory is missing or empty
    elif [ ! -d "$LANCEDB_PATH" ] || [ -z "$(ls -A "$LANCEDB_PATH" 2>/dev/null)" ]; then
        mkdir -p "$LANCEDB_PATH"
        echo "Downloading LanceDB from $LANCEDB_DOWNLOAD_URL..."
        
        # Handle Google Drive Links natively using gdown or fallback to standard curl
        case "$LANCEDB_DOWNLOAD_URL" in
            *"drive.google.com"*)
                echo "Detected Google Drive link. Using robust gdown for large file download..."
                FILE_ID=$(echo "$LANCEDB_DOWNLOAD_URL" | sed -n 's/.*\/d\/\([a-zA-Z0-9_-]*\).*/\1/p')
                if [ -n "$FILE_ID" ]; then
                    gdown "$FILE_ID" -O lancedb.tar.gz
                else
                    gdown --fuzzy "$LANCEDB_DOWNLOAD_URL" -O lancedb.tar.gz
                fi
                ;;
            *)
                # Standard direct download (S3, GitHub Releases, etc.)
                curl -L "$LANCEDB_DOWNLOAD_URL" -o lancedb.tar.gz
                ;;
        esac
        
        echo "Extracting LanceDB..."
        # Extract into the volume
        tar --warning=no-unknown-keyword -xzf lancedb.tar.gz -C "$LANCEDB_PATH"
        
        # Cross-platform zipline fix: if it extracted into a nested 'lancedb' folder, move it up
        if [ -d "$LANCEDB_PATH/lancedb" ]; then
            mv "$LANCEDB_PATH"/lancedb/* "$LANCEDB_PATH"/
            rm -rf "$LANCEDB_PATH"/lancedb
        fi
        
        # Clean up macOS AppleDouble hidden files (._*) which corrupt LanceDB parsers
        find "$LANCEDB_PATH" -type f -name "._*" -delete
        
        rm lancedb.tar.gz
        echo "LanceDB successfully extracted to $LANCEDB_PATH"
    else
        echo "LanceDB already exists at $LANCEDB_PATH. Skipping download."
    fi
else
    echo "No LANCEDB_DOWNLOAD_URL provided. Skipping auto-download."
fi

# Pass control to uvicorn, expanding $PORT set by Railway (falls back to 8000)
exec uvicorn src.backend.main:app --host 0.0.0.0 --port "${PORT:-8000}"
