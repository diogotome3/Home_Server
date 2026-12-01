# Step 0 — Instalar o Debian

## Objetivos

- Substituir o Windows por um **Debian sem ambiente gráfico** (leve, só terminal).
- Conseguir **aceder ao servidor por SSH** a partir do PC.
- Confirmar que o **disco está saudável**.
- Garantir que o servidor **continua a funcionar com a tampa fechada**.

## O que foi feito

### 1. Preparar a pen de instalação (no PC com Linux)

Descarregar a imagem netinst do Debian e a lista de checksums:

```bash
wget -r -np -nd -A 'debian-*-amd64-netinst.iso' https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/
wget https://cdimage.debian.org/debian-cd/current/amd64/iso-cd/SHA512SUMS
```

Verificar que a imagem não está corrompida (tem de dar `OK`):

```bash
sha512sum -c --ignore-missing SHA512SUMS
```

Gravar a imagem na pen. `sdX` é o nome da pen, que se vê com `lsblk` (no meu caso, `sda`):

```bash
sudo umount /dev/sdX* 2>/dev/null
sudo dd if=debian-*-amd64-netinst.iso of=/dev/sdX bs=4M status=progress conv=fsync
sync
lsblk
```

> **Lição aprendida:** `sdX` tem de ser trocado pelo nome real da pen. Escrito à letra, o `dd` cria um ficheiro em `/dev` em vez de gravar na pen.

### 2. Configurar a BIOS

- Entrar na BIOS: manter o **F2** carregado e ligar o PC.
- **SVM Mode** (virtualização): não aparece nesta BIOS. Verificar mais tarde no Debian com `lscpu | grep -i virtual`.
- **Fast Boot:** `Disabled`, para a BIOS detetar a pen USB.
- **Secure Boot Control:** `Disabled`, porque esta BIOS de 2012 rejeitava a assinatura do instalador do Debian ("Secure Boot Violation").

### 3. Instalar o Debian

| Passo | Escolha |
| --- | --- |
| Arranque | Pen ligada; em **Save & Exit**, arrancar pela pen |
| Locale | `en_US.UTF-8` |
| Rede | Wireless (ainda sem cabo), segurança **WPA/WPA2 PSK**, IP por DHCP |
| Hostname / domínio | `HomeLab` / domínio em branco |
| Password de root | Em branco, para o utilizador ficar com `sudo` |
| Partições | Guided — use entire disk and set up LVM, **All files in one partition** |
| Mirror | `deb.debian.org`, proxy em branco |
| Software selection | Só **SSH server** e **standard system utilities** (sem ambiente gráfico) |
| GRUB | Instalado no disco principal (`/dev/sda`) |
| Fim | Tirar a pen quando o instalador pedir e reiniciar |

### 4. Ver o IP do servidor

```bash
ip -brief address
```

O IP do servidor aparece na linha da interface Wi-Fi (o nome começa por `wl`). Por Wi-Fi e DHCP, o IP pode mudar depois de um reinício (aconteceu logo no primeiro), por isso é preciso confirmá-lo depois de cada arranque. O IP fixo será configurado no Step 2, já com o cabo.

### 5. Verificar a saúde do disco

O portátil é antigo, por isso confirmei o estado do HDD com o `smartmontools`:

```bash
sudo smartctl -H /dev/sda
sudo smartctl -A /dev/sda | grep -Ei 'reallocated|pending|uncorrectable|power_on'
```

**Resultado:** `PASSED`, com 0 setores realocados, pendentes ou irrecuperáveis, e cerca de 4082 horas de uso.

Teste completo à superfície do disco (cerca de 1–2 horas):

```bash
sudo smartctl -t long /dev/sda       # iniciar o teste
sudo smartctl -l selftest /dev/sda   # ver o resultado
```

O serviço `smartd` ficou ativo e vigia o disco em segundo plano. Os avisos no Discord serão configurados mais tarde, na fase de monitorização.

### 6. Não suspender ao fechar a tampa

```bash
sudo mkdir -p /etc/systemd/logind.conf.d
printf '[Login]\nHandleLidSwitch=ignore\nHandleLidSwitchExternalPower=ignore\nHandleLidSwitchDocked=ignore\n' | sudo tee /etc/systemd/logind.conf.d/lid.conf
sudo systemctl restart systemd-logind
```

Com a tampa fechada, o ecrã desliga-se mas o servidor continua a correr.

### 7. Aceder por SSH

```bash
ssh <utilizador>@<ip-do-servidor>
```

Dar permissão ao utilizador para ler os logs do sistema sem `sudo` (aplica-se depois de sair e voltar a entrar):

```bash
sudo usermod -aG systemd-journal,adm $USER
```

Testes à ligação:

```bash
hostname              # deve mostrar HomeLab
uptime                # tempo ligado e carga do CPU
ip -brief address     # IP e interface Wi-Fi
free -h               # RAM usada e livre
df -h /               # espaço em disco
systemctl status ssh  # deve estar "active (running)"
journalctl -u ssh -n 20   # últimos logins por SSH
```

### 8. Desligar o servidor em segurança

O portátil não tem bateria, por isso tirar o carregador é um corte de energia. Antes de o mudar de sítio:

```bash
sudo poweroff
```

Só depois de o ecrã e as luzes se apagarem é que se desliga o carregador.

## Próximo passo

**Step 1:** segurança base (login por chave SSH, desligar o login por password, firewall `ufw` e atualizações automáticas).
