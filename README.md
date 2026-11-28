# wallpaper

CLI para listar e aplicar os wallpapers locais do Wallpaper Engine em todos os monitores ativos do Hyprland. O processo roda como serviço de usuário do systemd, com áudio desativado.

## Instalação

No **Arch Linux ou Omarchy**, execute como usuário comum:

```bash
curl -fsSL https://raw.githubusercontent.com/brasga-a/wp/main/install.sh | bash
```

O instalador coloca `wallpaper` em `~/.local/bin`, instala as dependências ausentes com `pacman` e usa `yay` ou `paru` para instalar `linux-wallpaperengine-git`. Sem um helper do AUR, baixa o pacote do AUR e usa `makepkg`. As dependências de compilação e as bibliotecas do motor são resolvidas pelo pacote. `sudo` é usado apenas quando necessário para os pacotes do sistema. A compilação do motor pode demorar.

Dependências: Bash, Python 3 (somente biblioteca padrão), curl, Hyprland (`hyprctl`), systemd (`systemctl` e `systemd-run`) e [linux-wallpaperengine](https://github.com/Almamu/linux-wallpaperengine). O instalador adiciona `base-devel` e Git quando precisa instalar o motor pelo AUR. Requer uma sessão Hyprland com systemd de usuário e suporte a OpenGL 3.3.

É necessário possuir e instalar o **Wallpaper Engine pelo Steam** e baixar os wallpapers pelo Workshop. Esses arquivos são obtidos pela sua conta do Steam; o instalador cuida das dependências Linux. Bibliotecas adicionais configuradas no Steam também são detectadas.

Se `~/.local/bin` ainda não estiver no seu `PATH`, adicione ao arquivo de inicialização do seu shell:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Também é possível instalar a partir do repositório:

```bash
git clone https://github.com/brasga-a/wp.git
cd wp
bash install.sh
```

Em outros sistemas Linux com as dependências já instaladas, ou para escolher outro destino:

```bash
bash install.sh --skip-deps --bin-dir "$HOME/.local/bin"
```

Execute o instalador novamente para atualizar o comando. Os padrões e propriedades existentes são preservados.

## Uso

```bash
wallpaper list               # IDs e nomes dos wallpapers locais
wallpaper 3308194562         # Aplica um wallpaper agora
wallpaper default 3308194562 # Salva a escolha para o início da sessão
wallpaper restore            # Aplica o padrão salvo
wallpaper stop               # Para a animação
wallpaper --help
```

`default` salva a escolha sem alterar o wallpaper atual. A seleção temporária por ID não substitui o padrão salvo.

Para restaurar o padrão ao entrar na sessão, acrescente à configuração de inicialização do Hyprland:

```ini
exec-once = ~/.local/bin/wallpaper restore
```

Em configurações Lua do Omarchy, use no `autostart.lua` onde `o` é o módulo Omarchy já importado:

```lua
o.exec_on_start(os.getenv("HOME") .. "/.local/bin/wallpaper restore")
```

O instalador não adiciona essa linha automaticamente. Caso utilize outro `--bin-dir`, ajuste o caminho na inicialização.

## Configuração e logs

O padrão fica em `~/.config/wallpaper/default`. Propriedades opcionais ficam em `~/.config/wallpaper/properties.json`:

```json
{
  "3308194562": {
    "time": 0
  }
}
```

Quando definido, `XDG_CONFIG_HOME` substitui `~/.config`. As propriedades disponíveis dependem do wallpaper; consulte `linux-wallpaperengine --list-properties <id>`.

```bash
journalctl --user -u wallpaper-cli.service
```

## Desenvolvimento

```bash
python3 -m unittest discover -v
bash -n install.sh
```

Licença [MIT](LICENSE). O motor e os conteúdos do Steam têm licenças próprias.
