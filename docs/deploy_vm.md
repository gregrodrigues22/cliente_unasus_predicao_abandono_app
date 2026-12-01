# Deploy na vm-apps-sp (Docker + Caddy)

Mesmo padrão do `demo_predicao_risco_mamario` (ver o `docs/deploy_vm.md` de lá para os detalhes da imagem). Diferenças: o repositório é **privado**, a porta é **3022** e há senha opcional no Caddy. Deploy e qualquer mudança em produção são sempre do Greg, ou com o ok dele.

Antes do deploy, `assets/metricas_explicacao.json` precisa ser o gerado em **modo real** (o do repositório começa com o sintético; a tela mostra a fonte embaixo das curvas).

## Roteiro (um passo por vez, no terminal SSH da VM)

1. Deploy key só deste repositório, somente leitura:
   ```bash
   ssh-keygen -t ed25519 -f ~/.ssh/deploy_abandono_unasus -N ""
   cat ~/.ssh/deploy_abandono_unasus.pub
   ```
   Cadastrar a chave pública em GitHub > repositório > Settings > Deploy keys (sem permissão de escrita). Depois, no `~/.ssh/config` da VM:
   ```
   Host github-abandono-unasus
     HostName github.com
     User git
     IdentityFile ~/.ssh/deploy_abandono_unasus
     IdentitiesOnly yes
   ```
2. Clonar:
   ```bash
   mkdir -p ~/app && git clone git@github-abandono-unasus:gregrodrigues22/cliente_unasus_predicao_abandono_app.git ~/app/cliente_unasus_predicao_abandono_app
   ```
3. Conferir que a porta está livre (não pode aparecer nada) e a memória:
   ```bash
   sudo ss -ltnp | grep 3022
   free -m
   ```
4. Subir:
   ```bash
   cd ~/app/cliente_unasus_predicao_abandono_app/deploy && docker compose up -d --build
   ```
5. Testar pela própria VM: `curl -s http://127.0.0.1:3022/ping` deve responder `"pong"`.
6. Caddy: copiar o bloco de `deploy/Caddyfile.host.exemplo` para `/etc/caddy/Caddyfile`, trocar `DOMINIO`, e se for usar senha gerar o hash com `caddy hash-password` e descomentar o `basic_auth`. Depois:
   ```bash
   sudo caddy validate --config /etc/caddy/Caddyfile && sudo systemctl reload caddy
   ```
7. Atualizar depois: `git -C ~/app/cliente_unasus_predicao_abandono_app pull` e repetir o passo 4.
