#!/bin/bash
# run.sh <жұмыс папкасы/scene> build | stills <сек...> | render <ұзақтығы> <шығатын.mp4>
set -e; cd "$1"; cmd=$2; shift 2
case $cmd in
build) [ -d node_modules/three ] || npm i --silent --no-save --no-package-lock three@0.170.0 esbuild@0.28.2
  python3 words.py; npx esbuild main.js --bundle --outfile=b.js --log-level=warning;;
stills) rm -rf stills; mkdir stills; node shot.js stills png "$@"; montage stills/*.png -tile 5x -geometry 360x+6+6 sheet.jpg;;
render) D=$1; O=$2; rm -rf frames; mkdir frames; P=()
  for i in 0 1 2; do node shot.js frames jpg 0 $D $i 3 & P+=($!); done; for p in ${P[@]}; do wait $p; done
  /opt/mzpro/bin/python sfx.py
  ffmpeg -v error -n -framerate 30 -pattern_type glob -i 'frames/*.jpg' -i mix.wav -map 0:v -map 1:a -c:v libx264 -crf 17 -preset fast -vf scale=in_color_matrix=bt601:in_range=pc:out_color_matrix=bt709:out_range=tv -pix_fmt yuv420p -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -c:a aac -b:a 192k -ar 48000 -movflags +faststart "$O";;
esac
