#!/usr/bin/env bash
# Cadangan SimLahan: basis data, berkas unggahan (private_files, media), .env.
#
# Pasang di server (sebagai root):
#   sudo install -m 755 scripts/simlahan-backup.sh /usr/local/bin/simlahan-backup
# Lalu jalankan tiap malam lewat cron dan sebelum setiap pembaruan.
#
# Disk penuh menghentikan PostgreSQL, jadi skrip ini:
# - menghapus cadangan lama SEBELUM menulis yang baru, dengan selalu
#   menyisakan KEEP_SETS cadangan lengkap terbaru;
# - menolak jalan bila ruang kosong tidak cukup;
# - menulis ke folder sementara, sehingga cadangan yang gagal tidak tersisa.
set -euo pipefail
umask 077

APP=${APP:-/opt/simlahan}
DEST=${DEST:-/var/backups/simlahan}
KEEP_DAYS=${KEEP_DAYS:-14}
KEEP_SETS=${KEEP_SETS:-3}
# Ruang yang harus tetap kosong setelah cadangan selesai ditulis.
MIN_FREE_MB=${MIN_FREE_MB:-5120}

fail() {
  echo "Cadangan GAGAL: $*" >&2
  exit 1
}

files_of() {
  printf '%s\n' "$DEST/db-$1.dump" "$DEST/private_files-$1.tar.gz" \
    "$DEST/media-$1.tar.gz" "$DEST/env-$1"
}

is_complete() {
  local file
  while read -r file; do
    [ -s "$file" ] || return 1
  done < <(files_of "$1")
}

# Cap waktu semua cadangan lengkap, terbaru lebih dulu.
complete_sets() {
  local path ts
  for path in "$DEST"/env-*; do
    [ -e "$path" ] || continue
    ts=${path##*/env-}
    if is_complete "$ts"; then echo "$ts"; fi
  done | sort -r
}

mkdir -p "$DEST"
chmod 700 "$DEST"
cd "$APP"

exec 9>"$DEST/.lock"
flock -n 9 || fail "cadangan lain masih berjalan."

# Sisa proses yang terputus (kunci di atas menjamin tidak sedang dipakai).
rm -rf -- "${DEST:?}"/.sementara-*

mapfile -t sets < <(complete_sets)
keep=" ${sets[*]:0:KEEP_SETS} "
while IFS= read -r -d '' path; do
  name=${path##*/}
  ts=${name#*-}
  ts=${ts%.dump}
  ts=${ts%.tar.gz}
  case "$keep" in *" $ts "*) continue ;; esac
  rm -f -- "$path"
done < <(
  find "$DEST" -maxdepth 1 -type f -mtime +"$KEEP_DAYS" \
    \( -name 'db-*.dump' -o -name 'private_files-*.tar.gz' \
    -o -name 'media-*.tar.gz' -o -name 'env-*' \) -print0
)

# Cadangan baru diperkirakan sebesar yang terakhir, ditambah 20%.
last_kb=0
if [ "${#sets[@]}" -gt 0 ]; then
  mapfile -t last_files < <(files_of "${sets[0]}")
  last_kb=$(du -ck -- "${last_files[@]}" | awk 'END {print $1}')
fi
free_mb=$(($(df -Pk "$DEST" | awk 'NR == 2 {print $4}') / 1024))
need_mb=$((last_kb * 12 / 10 / 1024 + MIN_FREE_MB))
if [ "$free_mb" -lt "$need_mb" ]; then
  fail "ruang kosong ${free_mb} MB, perlu ${need_mb} MB. Kosongkan disk dulu."
fi

TS=$(date +%Y%m%d-%H%M)
TMP="$DEST/.sementara-$TS"
trap 'rm -rf -- "${TMP:?}"' EXIT
mkdir "$TMP"

# shellcheck disable=SC2016  # variabel dibaca di dalam kontainer db
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -Fc "$POSTGRES_DB"' \
  </dev/null >"$TMP/db-$TS.dump"
# "cat" menghabiskan sisa masukan agar docker tidak menulis ke pipa tertutup.
# shellcheck disable=SC2016
docker compose exec -T db sh -c \
  'pg_restore --list >/dev/null; hasil=$?; cat >/dev/null; exit "$hasil"' \
  <"$TMP/db-$TS.dump" || fail "hasil pg_dump tidak dapat dibaca."
for volume in private_files media; do
  docker run --rm -v "simlahan_$volume:/data:ro" -v "$TMP:/backup" alpine \
    tar czf "/backup/$volume-$TS.tar.gz" -C /data .
done
cp .env "$TMP/env-$TS"

mv -f -- "$TMP"/* "$DEST/"
echo "Cadangan selesai: $DEST ($TS), $(du -ch "$DEST"/*-"$TS"* | awk 'END {print $1}')"
