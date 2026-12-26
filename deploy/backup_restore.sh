#!/usr/bin/env bash
# Backup and restore helper for OmniNotary PostgreSQL database.
# Usage:
#   ./backup_restore.sh backup [output_file.dump]
#   ./backup_restore.sh restore <input_file.dump>

set -euo pipefail

DB_NAME="${DB_NAME:-omninotary}"
DB_USER="${DB_USER:-omninotary}"
DB_HOST="${DB_HOST:-127.0.0.1}"
DB_PORT="${DB_PORT:-5432}"

MODE="${1:-backup}"
FILE="${2:-omninotary_$(date +%Y%m%d_%H%M%S).dump}"

case "$MODE" in
  backup)
    echo "Creating PostgreSQL custom-format backup: $FILE"
    pg_dump -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -F c -b -v -f "$FILE" "$DB_NAME"
    echo "Backup completed: $FILE"
    ;;
  restore)
    if [[ ! -f "$FILE" ]]; then
      echo "Backup file not found: $FILE" >&2
      exit 1
    fi
    echo "Restoring PostgreSQL backup from: $FILE into $DB_NAME"
    pg_restore -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d "$DB_NAME" --clean --if-exists -v "$FILE"
    echo "Restore completed."
    ;;
  *)
    echo "Usage: $0 {backup|restore} [filename]" >&2
    exit 1
    ;;
esac
