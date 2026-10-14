#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_ROOT="${1:-${GAOKAO_BACKUP_ROOT:-${ROOT_DIR}/var/backups}}"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
SNAPSHOT_DIR="${BACKUP_ROOT}/backup-${TIMESTAMP}"
KEEP_COUNT="${GAOKAO_BACKUP_KEEP:-7}"
ADMIN_DB="${GAOKAO_DB_PATH:-${ROOT_DIR}/data/orders/admin.db}"
ORDERS_DB="${GAOKAO_ORDERS_DB_PATH:-${ROOT_DIR}/data/orders.db}"
SHARE_DB="${GAOKAO_SHARE_DB_PATH:-${ROOT_DIR}/data/share/short_links.db}"
SHARE_REPORT_DIR="${GAOKAO_SHARE_REPORT_DIR:-${ROOT_DIR}/data/share/reports}"
EXAMPLE_REPORT_DIR="${ROOT_DIR}/data/examples"
PORTAL_UPLOAD_DIR="${GAOKAO_PORTAL_UPLOAD_DIR:-${ROOT_DIR}/data/portal_uploads}"
ENV_FILE="${GAOKAO_BACKUP_ENV_FILE:-}"
CONFIG_DIR="${GAOKAO_BACKUP_CONFIG_DIR:-}"
SECRETS_DIR="${GAOKAO_BACKUP_SECRETS_DIR:-}"
# 敏感文件（.env / secrets）默认不落明文快照；提供口令时打入独立加密包。
GPG_PASSPHRASE="${GAOKAO_BACKUP_GPG_PASSPHRASE:-}"
# 异地目标（可选）：支持 rclone 远端 或 ssh/scp 主机。变量化，未配置即跳过。
OFFSITE_RCLONE_REMOTE="${GAOKAO_BACKUP_OFFSITE_RCLONE_REMOTE:-}"
OFFSITE_SCP_TARGET="${GAOKAO_BACKUP_OFFSITE_SCP_TARGET:-}"
ORDER_ARTIFACT_HELPER="${ROOT_DIR}/scripts/backup_collect_order_artifacts.py"

log() {
  printf '[backup-snapshot] %s\n' "$1"
}

copy_file_to() {
  local src="$1"
  local dest="$2"
  if [[ -n "$src" && -f "$src" ]]; then
    mkdir -p "$(dirname "$dest")"
    cp "$src" "$dest"
    log "copied file: $src -> $dest"
  else
    log "skip missing file: ${src:-<empty>}"
  fi
}

copy_sqlite_to() {
  local src="$1"
  local dest="$2"
  if [[ -n "$src" && -f "$src" ]]; then
    mkdir -p "$(dirname "$dest")"
    python3 - "$src" "$dest" <<'PY'
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

src_path = Path(sys.argv[1]).resolve()
dest_path = Path(sys.argv[2]).resolve()
if dest_path.exists():
    dest_path.unlink()

with sqlite3.connect(f"{src_path.as_uri()}?mode=ro", uri=True) as source_conn:
    with sqlite3.connect(dest_path) as dest_conn:
        source_conn.backup(dest_conn)
        dest_conn.commit()
PY
    log "copied sqlite snapshot: $src -> $dest"
  else
    log "skip missing sqlite file: ${src:-<empty>}"
  fi
}

copy_dir_to() {
  local src="$1"
  local dest="$2"
  if [[ -n "$src" && -d "$src" ]]; then
    mkdir -p "$dest"
    cp -R "$src/." "$dest/"
    log "copied directory: $src -> $dest"
  else
    log "skip missing directory: ${src:-<empty>}"
  fi
}

copy_order_artifacts_to() {
  local orders_db="$1"
  local dest="$2"
  if [[ -z "$orders_db" || ! -f "$orders_db" ]]; then
    log "skip order artifacts, missing orders db: ${orders_db:-<empty>}"
    return
  fi

  mkdir -p "$dest"
  local summary
  summary="$(python3 "$ORDER_ARTIFACT_HELPER" --orders-db "$orders_db" --output-dir "$dest")"
  log "copied order artifacts: $summary"
}

write_manifest() {
  ADMIN_DB="$ADMIN_DB" \
  ORDERS_DB="$ORDERS_DB" \
  SHARE_DB="$SHARE_DB" \
  SHARE_REPORT_DIR="$SHARE_REPORT_DIR" \
  EXAMPLE_REPORT_DIR="$EXAMPLE_REPORT_DIR" \
  PORTAL_UPLOAD_DIR="$PORTAL_UPLOAD_DIR" \
  ENV_FILE="$ENV_FILE" \
  CONFIG_DIR="$CONFIG_DIR" \
  SECRETS_DIR="$SECRETS_DIR" \
  python3 - "$SNAPSHOT_DIR" <<'PY'
from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
manifest_path = root / "manifest.json"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


manifest = {
    "generated_at": root.name.removeprefix("backup-"),
    "snapshot_dir": str(root),
    "source_paths": {
        "admin_db": os.environ.get("ADMIN_DB", ""),
        "orders_db": os.environ.get("ORDERS_DB", ""),
        "share_db": os.environ.get("SHARE_DB", ""),
        "share_report_dir": os.environ.get("SHARE_REPORT_DIR", ""),
        "example_report_dir": os.environ.get("EXAMPLE_REPORT_DIR", ""),
        "portal_upload_dir": os.environ.get("PORTAL_UPLOAD_DIR", ""),
        "env_file": os.environ.get("ENV_FILE", ""),
        "config_dir": os.environ.get("CONFIG_DIR", ""),
        "secrets_dir": os.environ.get("SECRETS_DIR", ""),
    },
    "files": [],
}

for path in sorted(root.rglob("*")):
    if not path.is_file() or path == manifest_path:
        continue
    manifest["files"].append(
        {
            "path": str(path.relative_to(root)),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
    )

manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
print(manifest_path)
PY
}

prune_old_snapshots() {
  local backup_root="$1"
  local keep_count="$2"
  if ! [[ "$keep_count" =~ ^[0-9]+$ ]] || (( keep_count < 1 )); then
    log "invalid GAOKAO_BACKUP_KEEP=$keep_count, skip prune"
    return
  fi

  mapfile -t snapshots < <(find "$backup_root" -mindepth 1 -maxdepth 1 -type d -name 'backup-*' | sort)
  local total="${#snapshots[@]}"
  if (( total <= keep_count )); then
    return
  fi

  local prune_count=$((total - keep_count))
  local i
  for ((i = 0; i < prune_count; i++)); do
    rm -rf "${snapshots[$i]}"
    log "pruned old snapshot: ${snapshots[$i]}"
  done
}

sync_offsite() {
  # 异地同步（可选）：优先 rclone 远端，其次 ssh/scp 主机；均未配置则跳过。
  local artifact="$1"
  if [[ -n "$OFFSITE_RCLONE_REMOTE" ]]; then
    if ! command -v rclone &>/dev/null; then
      log "WARN: GAOKAO_BACKUP_OFFSITE_RCLONE_REMOTE set but rclone not found; skip offsite"
      return
    fi
    log "offsite (rclone): $artifact -> $OFFSITE_RCLONE_REMOTE"
    rclone copy "$artifact" "$OFFSITE_RCLONE_REMOTE" && log "offsite rclone ok" \
      || log "WARN: offsite rclone failed"
    return
  fi
  if [[ -n "$OFFSITE_SCP_TARGET" ]]; then
    log "offsite (scp): $artifact -> $OFFSITE_SCP_TARGET"
    scp -q "$artifact" "$OFFSITE_SCP_TARGET" && log "offsite scp ok" \
      || log "WARN: offsite scp failed"
    return
  fi
  log "offsite: no target configured, skip"
}

main() {
  mkdir -p "$SNAPSHOT_DIR"
  log "snapshot dir: $SNAPSHOT_DIR"

  copy_sqlite_to "$ADMIN_DB" "$SNAPSHOT_DIR/db/$(basename "$ADMIN_DB")"
  copy_sqlite_to "$ORDERS_DB" "$SNAPSHOT_DIR/db/$(basename "$ORDERS_DB")"
  copy_sqlite_to "$SHARE_DB" "$SNAPSHOT_DIR/db/$(basename "$SHARE_DB")"
  copy_dir_to "$SHARE_REPORT_DIR" "$SNAPSHOT_DIR/files/reports"
  copy_dir_to "$EXAMPLE_REPORT_DIR" "$SNAPSHOT_DIR/files/examples"
  copy_dir_to "$PORTAL_UPLOAD_DIR" "$SNAPSHOT_DIR/files/portal_uploads"
  copy_order_artifacts_to "$ORDERS_DB" "$SNAPSHOT_DIR/files/order_artifacts"
  # 部署配置/密钥先入快照（恢复需要），随后由整包加密保证不落明文（T1-9）
  copy_file_to "$ENV_FILE" "$SNAPSHOT_DIR/config/.env"
  copy_dir_to "$CONFIG_DIR" "$SNAPSHOT_DIR/config/deploy"
  copy_dir_to "$SECRETS_DIR" "$SNAPSHOT_DIR/secrets"

  local manifest_path
  manifest_path="$(write_manifest)"
  log "manifest written: $manifest_path"

  # M2/T1-9: 整包对称加密（需 GAOKAO_BACKUP_GPG_PASSPHRASE）。
  # .env/secrets 只以密文形态留在备份介质上；恢复侧解包后再喂给 backup_restore_smoke。
  if [[ -n "${GPG_PASSPHRASE}" ]] && command -v gpg &>/dev/null; then
    local enc_path="${SNAPSHOT_DIR}.tar.gz.gpg"
    tar czf - -C "$(dirname "$SNAPSHOT_DIR")" "$(basename "$SNAPSHOT_DIR")" \
      | gpg --batch --yes --cipher-algo AES256 \
          --passphrase "$GPG_PASSPHRASE" \
          --symmetric --output "$enc_path"
    if [[ -f "$enc_path" ]]; then
      rm -rf "$SNAPSHOT_DIR"
      log "snapshot encrypted: $enc_path"
      sync_offsite "$enc_path"
      prune_old_snapshots "$BACKUP_ROOT" "$KEEP_COUNT"
      printf '%s\n' "$enc_path"
      return
    fi
    log "WARN: gpg encryption failed"
  fi

  if [[ -n "${GPG_PASSPHRASE}" ]]; then
    # 声明了加密但 gpg 缺失/失败：fail-safe，绝不落明文密钥。
    log "FATAL-safe: GAOKAO_BACKUP_GPG_PASSPHRASE set but encryption unavailable; removing plaintext secrets"
    rm -rf "$SNAPSHOT_DIR/secrets" "$SNAPSHOT_DIR/config/.env"
  fi
  prune_old_snapshots "$BACKUP_ROOT" "$KEEP_COUNT"
  log "backup snapshot finished"
  sync_offsite "$SNAPSHOT_DIR"
  printf '%s\n' "$SNAPSHOT_DIR"
}

main "$@"
