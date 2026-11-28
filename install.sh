#!/usr/bin/env bash
# Instala o CLI wallpaper e suas dependências no Arch Linux/Omarchy.
set -euo pipefail

usage() {
  cat <<'EOF'
Uso: bash install.sh [--skip-deps] [--bin-dir DIRETORIO]

  --skip-deps  Verifica as dependências, sem instalar pacotes.
  --bin-dir   Destino do comando (padrão: ~/.local/bin).
  --help      Mostra esta ajuda.

Instalação remota:
  curl -fsSL https://raw.githubusercontent.com/brasga-a/wp/main/install.sh | bash

Execute como usuário comum; sudo será usado apenas para instalar pacotes.
EOF
}

die() { printf 'install: %s\n' "$*" >&2; exit 1; }

as_root() {
  command -v sudo >/dev/null || die 'Instale sudo para permitir a instalação dos pacotes.'
  sudo "$@"
}

install_dependencies() {
  command -v pacman >/dev/null || die 'Instalação automática disponível para Arch Linux/Omarchy. Em outros sistemas, instale as dependências e use --skip-deps.'
  local -a packages=()
  command -v python3 >/dev/null || packages+=(python)
  command -v curl >/dev/null || packages+=(curl)
  command -v hyprctl >/dev/null || packages+=(hyprland)
  if ! command -v systemctl >/dev/null || ! command -v systemd-run >/dev/null; then
    packages+=(systemd)
  fi
  if ! command -v linux-wallpaperengine >/dev/null; then
    packages+=(base-devel git)
  fi
  if ((${#packages[@]})); then
    as_root pacman -S --needed --noconfirm "${packages[@]}"
  fi
  if ! command -v linux-wallpaperengine >/dev/null; then
    # O gerenciador do AUR resolve também as bibliotecas e dependências de build.
    if command -v yay >/dev/null; then
      yay -S --needed --noconfirm linux-wallpaperengine-git
    elif command -v paru >/dev/null; then
      paru -S --needed --noconfirm linux-wallpaperengine-git
    else
      git clone https://aur.archlinux.org/linux-wallpaperengine-git.git "$temporary/engine"
      (cd "$temporary/engine" && makepkg --syncdeps --install --needed --noconfirm)
    fi
  fi
}

main() {
  local skip_deps=0 bin_dir="$HOME/.local/bin" source_dir='' executable
  while (($#)); do
    case "$1" in
      --skip-deps) skip_deps=1; shift ;;
      --bin-dir)
        [[ $# -ge 2 && -n $2 ]] || die '--bin-dir exige um diretório.'
        bin_dir=$2; shift 2 ;;
      --help|-h) usage; return ;;
      *) die "Argumento desconhecido: $1" ;;
    esac
  done
  [[ $EUID -ne 0 ]] || die 'Execute sem sudo. O comando será instalado para o seu usuário.'
  [[ $(uname -s) == Linux ]] || die 'Este comando requer Linux.'

  temporary=$(mktemp -d)
  trap 'rm -rf -- "$temporary"' EXIT
  if (( ! skip_deps )); then
    install_dependencies
  fi
  for executable in python3 curl hyprctl systemctl systemd-run linux-wallpaperengine; do
    command -v "$executable" >/dev/null || die "Dependência ausente: $executable"
  done

  if [[ -n ${BASH_SOURCE[0]:-} && -f ${BASH_SOURCE[0]} ]]; then
    source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
  fi
  if [[ -n $source_dir && -f $source_dir/wallpaper ]]; then
    cp -- "$source_dir/wallpaper" "$temporary/wallpaper"
  else
    curl --fail --silent --show-error --location --retry 3 \
      https://raw.githubusercontent.com/brasga-a/wp/main/wallpaper \
      --output "$temporary/wallpaper"
  fi
  # Valida o download antes de substituir uma instalação existente.
  python3 -c 'import ast, pathlib, sys; ast.parse(pathlib.Path(sys.argv[1]).read_text(encoding="utf-8"))' "$temporary/wallpaper"
  python3 "$temporary/wallpaper" --help >/dev/null
  mkdir -p -- "$bin_dir"
  install -m 755 -- "$temporary/wallpaper" "$bin_dir/wallpaper"

  printf '\nInstalado: %s/wallpaper\n' "$bin_dir"
  case ":$PATH:" in
    *":$bin_dir:"*) ;;
    *) printf 'Adicione este diretório ao PATH do seu shell: %s\n' "$bin_dir" ;;
  esac
  printf '%s\n' \
    'Instale o Wallpaper Engine pelo Steam e baixe seus wallpapers no Workshop.' \
    'Depois execute: wallpaper list' \
    'Para escolher o padrão: wallpaper default <id>' \
    'Para restaurá-lo no login, adicione wallpaper restore à inicialização do Hyprland.'
}

main "$@"
