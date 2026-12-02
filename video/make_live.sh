#!/usr/bin/env bash
# make_live.sh IN.webm OUT.mp4 SPEED "LABEL" [START_SECONDS]
# Speeds the screen recording up, fits it to 1280x720 and burns a label on top.
set -e
IN=$1; OUT=$2; SPEED=$3; LABEL=$4; START=${5:-0}
FONT=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
ffmpeg -v error -y -ss "$START" -i "$IN" -vf "setpts=PTS/${SPEED},fps=25,scale=1280:720:force_original_aspect_ratio=decrease,pad=1280:720:(ow-iw)/2:(oh-ih)/2:color=0b3d2e,drawbox=x=0:y=0:w=iw:h=34:color=black@0.6:t=fill,drawtext=fontfile=${FONT}:text='${LABEL}':x=12:y=8:fontsize=18:fontcolor=white" \
  -an -c:v libx264 -pix_fmt yuv420p -preset veryfast -crf 21 "$OUT"
ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUT"
