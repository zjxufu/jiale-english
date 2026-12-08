#!/usr/bin/env bash
# 重跑顺序.sh — 家乐英语启蒙（Jiale English）数据/音频重建的唯一正确顺序
#
# 背景（2026-12-07 排雷，前一会话被点名两次未建）：
#   tools/build.py 重跑会重写 word 分片，把 exampleSentence 重置回通用模板、
#   并把 fallbackImageUrl 置空——会冲掉已完成的例句手写返工（用户正则 0/1000）
#   与 1000 条 example 音频。任何情况下重跑 build.py，必须紧跟本脚本第 4、5 步。
#
# 用法：
#   bash tools/重跑顺序.sh          # 真跑（先自动备份）
#   DRY_RUN=1 bash tools/重跑顺序.sh # 只打印步骤不执行
set -euo pipefail

ROOT="/home/huarun/jiale-english"
TMPDIR=${JLE_TMP:-/tmp}; export TMPDIR
cd "$ROOT"

if [ "${DRY_RUN:-0}" = "1" ]; then
  RUN() { echo "[dry-run] $*"; }
else
  RUN() { echo "[run] $*"; "$@"; }
fi

# ── 0. 前置闸 ────────────────────────────────────────────────
# 0a. 不许在别的跑批进行中抢锁
if pgrep -af "gen_audio|build_(sentences|stories)?\.py" | grep -v "重跑顺序" >/dev/null; then
  echo "FATAL: 检测到其他生成进程在跑，先停手，勿并发写同一批文件"; exit 1
fi
# 0b. git 锁探测
[ -e .git/index.lock ] && { echo "FATAL: .git/index.lock 存在，等提交方收手"; exit 1; }
# 0c. 数据源在位（build.py 依赖 ECDICT 等）
SRC=${JLE_TMP:-/tmp}/sources
[ -f "$SRC/ecdict.csv" ] || { echo "FATAL: $SRC/ecdict.csv 缺失，build 会产出半空词库"; exit 1; }
# 0d. 备份 data/ 与 audio-manifest（改坏可整体回退）
BAK="$TMPDIR/rebuild-backup-$(date +%m%d-%H%M%S)"
mkdir -p "$BAK"
cp -a data tools/audio-manifest.json "$BAK/"
echo "[backup] $BAK"

# ── 1. 对比辨析素材刷新（须在 build 前，build 会合并它）────────
RUN python3 tools/compare_extra.py

# ── 2. 词库重建（雷区：例句回模板、fallbackImageUrl 置空）──────
RUN python3 tools/build.py

# ── 3. 首字 SVG 兜底回填（fallbackImageUrl / fallbackLicense）──
RUN python3 tools/gen_letter_svg.py

# ── 3b. 视觉返工回填（缺陷二：emoji 精确化 + 主题插画 topicIllustration）──
#       build.py 会把 emoji 重置回 EMOJI_MAP/TOPIC 兜底，必须紧跟本步覆盖回来；
#       只改 emoji/topicIllustration，不碰例句与音频路径，故不影响第 4/5 步。
RUN python3 tools/apply_visuals.py
# ── 3a. similar note 术语改人话（编辑距离→只差N个字母；不重跑 build）──
RUN python3 tools/fix_similar_note.py


# ── 4. 例句终返工（手写覆盖 + 增量重生成改动的 example 音频）───
#      这一步是排雷核心：漏跑 = 例句退回通用模板且音频文本不一致
RUN python3 tools/example_fix.py

# ── 5. 音频补全（断点续跑，只补缺失/变化项）────────────────────
RUN python3 tools/gen_audio.py --concurrency 6 --chunk 20

# ── 5b. 故事动画标记（缺陷三：scene + 每行 fx；幂等、不碰音频）──
RUN python3 tools/gen_story_anim.py

# ── 5b2. phrases/forms 扩展音频（六类里无 id 者）+ 回填 audio 字段 ──
#      生成 audio/phrase/pNNNN.mp3（去重排序编号）+ map，再回填；必须在 5c 刷 index 之前，
#      否则 index.audioCount 不含 audio/phrase、qc 的 phrase 类对账会缺。断点续跑、失败清单单独出。
RUN python3 tools/gen_extra_audio.py --all
RUN python3 tools/gen_extra_audio.py --backfill

# ── 5b3. 收编值守投递的图片 incoming/img-word → img/word + 回填 realImageUrl ──
RUN python3 tools/ingest_images.py

# ── 5b4. 字母名音频（audio/letter/<x>.mp3，26 条；字母模块数据源 data/letters.json）──
#        增量续跑；必须在 5c 刷 index 前，否则 audioCount 不含 audio/letter、qc letter 类对账会缺。
RUN python3 tools/pick_letter_words.py
RUN python3 tools/gen_letter_audio.py

# ── 5c. 刷新 index.json 展示数字（audioCount/imgCount/counts）────────
#      漏了这步 = 首页「音频 N」等数字停在旧构建快照（曾 audioCount 报 7998、实际 9575）。
#      只重算 index.json，绝不跑 build.py（那会重写 word 分片、冲掉例句返工）。
RUN python3 tools/refresh_index.py

# ── 6. 质检闸门（qc.py 末尾已接 qc_audio.run(strict=True)）─────
#      非零退出 = 本次重建判失败，禁止直接交付/推库
RUN python3 tools/qc.py

# ── 7. 离线音频分片包（APK「一键下载离线音频」用；每包 ≤55MB，manifest 记 sha）──
#      数据变了必须重生成，否则离线包陈旧；产物落 /home/huarun/tools/jle-apk/offline-audio（不入库，避免公开仓翻倍）。
RUN python3 tools/build_offline_audio_zips.py --out /home/huarun/tools/jle-apk/offline-audio

echo "OK: 重跑链完成。若第 6 步非零退出，用 $BAK 整体回退 data/ 与 manifest。"
echo "注意：本脚本刻意【不跑】build_sentences.py / build_stories.py——"
echo "语句与故事含人工返工（手写句池、故事中文串写修复），重跑生成器会冲掉成品；"
echo "确需重跑属单独拍板事项。"
