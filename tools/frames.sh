#!/bin/sh
# Кадры для телефона: tools/out/stage/*.png (render.py stage) → public/img/stage/*.webp
set -e
cd "$(dirname "$0")/.."
in=tools/out/stage
out=public/img/stage
mkdir -p "$out"
for f in $in/b*.png $in/p-*.png $in/f-*.png; do
  magick "$f" -quality 82 "$out/$(basename "$f" .png).webp"
done
# диагностика: виновная деталь светится, остальное приглушено
n=1
for part in suspension hub disc caliper rim tire; do
  magick $in/b$n.png -alpha off -write mpr:car -evaluate multiply 0.4 \
    \( $in/m-$part.png -alpha extract -write mpr:mask -blur 0x14 -evaluate multiply 0.6 -background '#ff6a20' -alpha shape -background black -flatten \) \
    -compose screen -composite \
    \( mpr:car -colorspace gray -sigmoidal-contrast 4x35% -colorspace sRGB +level-colors '#6e1c00,#ffc08a' \) \
    mpr:mask -compose over -composite -quality 82 $out/x-$part.webp
  n=$((n + 1))
done
