#!/bin/bash
set -e

LANCEDB_PATH="${LANCEDB_PATH:-/app/lancedb}"

if [ -n "$LANCEDB_DOWNLOAD_URL" ]; then
    # Check if directory is missing or empty
    if [ ! -d "$LANCEDB_PATH" ] || [ -z "$(ls -A "$LANCEDB_PATH")" ]; then
        echo "Downloading LanceDB from $LANCEDB_DOWNLOAD_URL..."
        
        # Handle Google Drive Links natively or fallback to standard curl
        if [[ "$LANCEDB_DOWNLOAD_URL" == *"drive.google.com"* ]]; then
            FILE_ID=$(echo "$LANCEDB_DOWNLOAD_URL" | sed -n 's/.*\/d\/\([a-zA-Z0-9_-]*\).*/\1/p')
            if [ -n "$FILE_ID" ]; then
                echo "Detected Google Drive link. Attempting specialized download..."
                
                # Step 1: Get the confirmation page and cookies
                curl -c cookies.txt -s -L "https://docs.google.com/uc?export=download&id=$FILE_ID" > confirm.html
                
                # Step 2: Extract the unique UUID required for downloading large files
                UUID=$(grep -o 'name="uuid" value="[^"]*"' confirm.html | sed 's/name="uuid" value="//;s/"//')
                
                if [ -n "$UUID" ]; then
                   echo "Successfully bypassed Google Drive Virus Scan Warning. Downloading 234MB database..."
                   curl -L -b cookies.txt "https://drive.usercontent.google.com/download?id=$FILE_ID&export=download&confirm=t&uuid=$UUID" -o lancedb.tar.gz
                else
                   # Fallback if UUID isn't found
                   echo "Could not parse Google Drive UUID. Attempting fallback download..."
                   CONFIRM=$(grep -o 'confirm=[^&"'"'"']*' confirm.html | sed 's/confirm=//' | head -n 1)
                   curl -L -b cookies.txt "https://docs.google.com/uc?export=download&id=$FILE_ID&confirm=$CONFIRM" -o lancedb.tar.gz
                fi
                
                rm -f cookies.txt confirm.html
            else
                echo "Could not parse Google Drive File ID. Falling back to standard curl."
                curl -L "$LANCEDB_DOWNLOAD_URL" -o lancedb.tar.gz
            fi
        else
            # Standard direct download (S3, GitHub Releases, etc.)
            curl -L "$LANCEDB_DOWNLOAD_URL" -o lancedb.tar.gz
        fi
        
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

# Pass control to the main CMD (uvicorn)
exec "$@"
