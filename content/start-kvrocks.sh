#!/bin/sh
set -eu
umask 077
: "${KVROCKS_AUTH:?missing cache credential}"
config=$(mktemp /tmp/lune-kvrocks.XXXXXX)
cat /var/lib/kvrocks/kvrocks.conf > "$config"
printf '\nrequirepass %s\n' "$KVROCKS_AUTH" >> "$config"
unset KVROCKS_AUTH
exec kvrocks -c "$config" --bind 0.0.0.0 --port 6666 \
    --dir /var/lib/kvrocks/data --pidfile /tmp/kvrocks.pid --log-dir stdout \
    --workers 2 --rocksdb.block_cache_size 32 --rocksdb.write_buffer_size 8 \
    --rocksdb.max_write_buffer_number 2
