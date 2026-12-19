#!/usr/bin/env bash
# Arrow through everyone's page. Enter opens it in Firefox, Ctrl+C closes the menu.
cd "$(dirname "$0")/den-debrief" 2>/dev/null && [ -s links.txt ] || { echo "no den-debrief/links.txt next to this script"; exit 1; }

names=(); files=()
while IFS=$'\t' read -r rank name file; do
  [ -n "$file" ] && names+=("#$rank  $name") && files+=("$file")
done < links.txt

old=$(stty -g)
cleanup() { stty "$old"; printf '\033[?25h\033[?1049l'; }
trap cleanup EXIT
trap 'exit 0' INT TERM
printf '\033[?1049h\033[?25l'

open_page() {
  if [ "$(uname)" = Darwin ]; then open -a Firefox "$PWD/$1"
  else nohup firefox "$PWD/$1" >/dev/null 2>&1 &
  fi
}

n=${#files[@]}; pos=0; top=0; msg=""
while true; do
  rows=$(( $(tput lines) - 4 )); [ "$rows" -lt 1 ] && rows=1
  [ "$pos" -lt "$top" ] && top=$pos
  [ "$pos" -ge $(( top + rows )) ] && top=$(( pos - rows + 1 ))
  printf '\033[H\033[2J'
  echo "Up/Down move   Enter open in Firefox   Ctrl+C close   ($(( pos + 1 ))/$n)"
  echo
  for (( i = top; i < n && i < top + rows; i++ )); do
    if [ "$i" -eq "$pos" ]; then printf '\033[7m > %s \033[0m\n' "${names[i]}"
    else printf '   %s\n' "${names[i]}"; fi
  done
  printf '%s' "$msg"; msg=""

  IFS= read -rsn1 key || break
  if [ "$key" = $'\033' ]; then read -rsn2 rest; key+=$rest; fi
  case "$key" in
    $'\033[A'|$'\033OA') pos=$(( (pos - 1 + n) % n )) ;;
    $'\033[B'|$'\033OB') pos=$(( (pos + 1) % n )) ;;
    "") open_page "${files[pos]}" && msg=$'\nopened '"${names[pos]}" || msg=$'\ncouldn\'t open Firefox' ;;
  esac
done
