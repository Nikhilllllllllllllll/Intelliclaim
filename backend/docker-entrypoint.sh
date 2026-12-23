
#!/bin/sh
set -eu

# Ensure the mounted Railway volume directories exist
mkdir -p /app/data/claim_docs/bills
mkdir -p /app/data/claim_docs/replies

# Give the application user permission to write to the volume
chown -R intelliclaim:intelliclaim /app/data

# Start the application as a non-root user
exec gosu intelliclaim "$@"
