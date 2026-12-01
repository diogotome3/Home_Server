# HomeServer

Home lab montado num portátil antigo para ganhar experiência prática em **redes**, **administração de sistemas Linux**, **cibersegurança** e **desenvolvimento**. Tudo o que é feito fica documentado neste repositório, passo a passo.

## Objetivos do projeto

- Administrar um servidor Linux sem ambiente gráfico, só por SSH.
- Correr serviços de rede reais em casa: DNS, VPN, partilha de ficheiros, monitorização e backups.
- Aplicar boas práticas de segurança (hardening, firewall, logs, deteção de intrusões).
- Usar Docker e infraestrutura como código, para que o servidor possa ser reconstruído a qualquer momento.
- Alojar e fazer o deploy de projetos próprios.

## Hardware

| Componente | Detalhe |
| --- | --- |
| Máquina | ASUS F550DP (família X550DP), 2014 |
| CPU | AMD A6-5350M, 2 núcleos, AMD-V |
| RAM | 4 GB DDR3 (cerca de 3,2 GB utilizáveis) |
| Disco | HDD HGST de 500 GB a 5400 rpm (SMART: `PASSED`) |
| Rede | Gigabit Ethernet + adaptador USB-Ethernet da ASUS + Wi-Fi Atheros |
| Bateria | Retirada |
| Sistema | Debian 13 (trixie), sem ambiente gráfico |
| Hostname | `HomeLab` |

## Rede

- Router da NOS, rede local privada.
- Servidor na sala, ao lado do router. Acesso por SSH a partir do PC com Linux.
- Por agora ligado por Wi-Fi; a passagem para cabo e o IP fixo fazem-se no Step 2.

## Princípios

- **O servidor é descartável:** a configuração vive em Git e os dados vivem em `/srv`, com backup. Reinstalar é rotina, não um desastre.
- **Nada exposto à internet** além da VPN.
- **Segredos nunca entram no Git** (passwords, chaves, tokens e webhooks ficam em ficheiros `.env` ignorados).
- **Documentar cada passo:** o que foi feito, porquê e o que correu mal.

## Fases

| Step | Tema | Estado |
| --- | --- | --- |
| [Step 0](Step0/README.md) | Instalar o Debian, SSH, saúde do disco | Concluído |
| Step 1 | Segurança base: chaves SSH, `ufw`, atualizações automáticas | Por fazer |
| Step 2 | Rede: passar para cabo, IP fixo, router da NOS, CGNAT | Por fazer |
| Step 3 | Docker e infraestrutura como código | Por fazer |
| Step 4 | AdGuard Home (DNS e bloqueio de anúncios) | Por fazer |
| Step 5 | VPN (WireGuard ou Tailscale) | Por fazer |
| Step 6 | Monitorização e alertas no Discord | Por fazer |
| Step 7 | Partilha de ficheiros (Samba) e backups (restic) | Por fazer |
| Step 8 | Caddy (HTTPS interno), Gitea e deploy de uma app | Por fazer |
| Step 9 | Segurança avançada e lab de router | Por fazer |

## Upgrades planeados

- **SSD SATA de 2,5":** sistema e serviços muito mais rápidos.
- **RAM:** 8 GB (oficial) ou 16 GB (2 × 8 GB DDR3L, a testar), para passar para o Proxmox com máquinas virtuais.
- **Caddy na baia do DVD:** o HDD atual passa a disco de dados e backups.
- **Mais tarde:** UPS, switch gerível com VLANs, mini-PC com OPNsense, lab de Active Directory.

## Estrutura do repositório

```
HomeServer/
├── README.md        ← este ficheiro
├── Step0/           ← instalação do Debian
│   └── README.md
├── Step1/           ← (a criar)
└── ...
```
