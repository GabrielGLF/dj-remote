# DJ Remote — celular como biblioteca de efeitos do VirtualDJ

Um app no celular para acionar filtros e efeitos no VirtualDJ do PC sem
usar o mouse. Você toca em **Echo** no celular e o VirtualDJ seleciona e
ativa o efeito no deck — a Hercules DJ Impulse 200 continua sendo a sua
controladora principal.

Na versão 2, o celular vira uma extensão da mesa: além de ligar os efeitos,
dá para controlar os knobs de cada efeito (velocidade, intensidade e mix),
o filtro do deck, loops de 1 a 8 batidas e o SYNC — tudo do lado da
controladora, sem tocar no PC.

**Para quem:** Gabriel — VirtualDJ Pro no PC, Hercules DJ Impulse 200, hobby.

```
Celular (http://<IP-do-PC>:5000) --Wi-Fi--> bridge.py --HTTP--> NetworkControlPlugin --> VirtualDJ
```

## Arquivos

| Arquivo      | O que é |
| ------------ | ------- |
| `bridge.py`  | Ponte em Python (só biblioteca padrão, sem instalar nada). Serve o app e repassa os toques para o VirtualDJ. |
| `index.html` | O app do celular: grade de efeitos, controle do efeito (knobs), filtro do deck, loop, SYNC, seletor de deck, status da conexão e configurações. |
| `README.md`  | Este guia. |
| `version.json` | Versão atual do app (ex.: `3.1.0`) e a lista de arquivos da atualização. |

## Atualizações automáticas

O projeto mora no GitHub: **github.com/GabrielGLF/dj-remote** (branch
`main`). A partir da versão 3.1.0, você não precisa mais baixar zip para
atualizar:

1. **Na inicialização**, a ponte consulta a versão no GitHub. Se houver
   versão nova, ela avisa no terminal e o app mostra um banner no topo:
   **“Nova versão X disponível”** com o botão **Atualizar agora**.
2. Toque em **Atualizar agora**: a ponte baixa os arquivos novos do
   GitHub e substitui os da pasta. O download só substitui os arquivos
   se **todos** baixarem — se a internet cair no meio, nada muda.
3. Depois de atualizar, **reinicie a ponte**: feche o terminal (Ctrl+C)
   e rode `python bridge.py` de novo. O código novo da ponte só entra
   depois do reinício. Recarregue o app no celular.

**Sem internet, tudo funciona como antes.** A consulta de versão falha
em silêncio e nenhum banner aparece — o app continua normal, sem atraso
na inicialização.

Você também pode dispensar o banner tocando no **X** — ele não volta
enquanto o app estiver aberto.

## O que você precisa

- PC com **VirtualDJ 2023 ou mais novo, licença Pro** (o plugin Network
  Control exige Pro — você já tem Pro).
- Celular Android ou iPhone na **mesma Wi-Fi** do PC.
- Python 3 no PC (já vem no Mac; no Windows, baixe em python.org e marque
  “Add python to PATH” na instalação).
- Nada para instalar com `pip`.

## Passo 1 — Ativar o plugin Network Control no VirtualDJ (só na 1ª vez)

1. No VirtualDJ, vá em **Config → Extensions → Effects → Other** e instale
   o plugin **“Network Control”**.
2. Abra o painel **Master** e, no menu **Master Effect → Auto-Start**,
   ative o **Network Control** (só instalar não basta: a porta só abre
   quando o plugin está ligado).
3. Clique na **engrenagem** ao lado do Network Control e configure:
   - **Porta: 8080** (padrão)
   - **Senha: deixe em branco** por enquanto (se colocar senha, veja
     “Senha” abaixo).
4. Deixe o VirtualDJ aberto.

## Passo 2 — Rodar a ponte no PC

1. Copie a pasta `dj-remote` para o PC (pen drive, Google Drive, etc.).
2. Abra o terminal:
   - **Windows:** Prompt de Comando ou PowerShell, entre na pasta:
     ```
     cd C:\caminho\para\dj-remote
     python bridge.py
     ```
   - **Mac:** Terminal, entre na pasta:
     ```
     cd ~/dj-remote
     python3 bridge.py
     ```
3. A ponte vai imprimir algo assim:
   ```
   App no celular (mesma Wi-Fi):  http://192.168.1.42:5000
   VirtualDJ (Network Control):   http://127.0.0.1:8080
   ```
4. Se o Windows perguntar sobre o firewall, clique em **Permitir** (é só
   rede local).

**Configuração avançada (opcional):** dá para mudar as portas e o host com
variáveis de ambiente antes de rodar:

```
# Windows (PowerShell)
$env:VDJ_PORT=8080; $env:BRIDGE_PORT=5000; python bridge.py

# Mac / Linux
VDJ_PORT=8080 BRIDGE_PORT=5000 python3 bridge.py
```

- `VDJ_HOST` (padrão `127.0.0.1`), `VDJ_PORT` (padrão `8080`),
  `VDJ_PASSWORD` (opcional), `BRIDGE_PORT` (padrão `5000`).

## Passo 3 — Abrir o app no celular

1. Com o celular na **mesma Wi-Fi** do PC, abra o navegador e digite o
   endereço impresso pela ponte, por exemplo `http://192.168.1.42:5000`.
   (Dica: salve como atalho na tela inicial — o app é feito para celular.)
2. O topo do app mostra **Conectado** (verde) quando a ponte consegue falar
   com o VirtualDJ, ou **Desconectado** (vermelho) quando não consegue.
3. Escolha o deck: **Deck 1**, **Deck 2** ou **Deck Ativo**.
4. Toque em um efeito. O botão fica rosa quando está ativo no app.
   Toque de novo para desligar. O efeito tocado vira o **efeito
   selecionado** e aparece no painel **Controle do efeito**, onde dá para
   mexer nos knobs dele (Velocidade, Intensidade e Mix) e ligar/desligar
   pelo botão grande.
5. **Filtro do deck:** arraste o slider (0% = só graves, 50% = neutro,
   100% = só agudos) ou toque em **Zerar filtro** para voltar a 50%.
6. **Loop:** toque em 1, 2, 4 ou 8 beats para entrar no loop; **Sair do
   loop** para sair.
7. **SYNC:** alinha o BPM do deck selecionado com o outro deck.

## Como testar (2 minutos)

1. Toque uma música no Deck 1 do VirtualDJ.
2. No celular, selecione **Deck 1** e toque em **Echo**.
3. Confirme no VirtualDJ: o efeito Echo deve aparecer ativado no Deck 1.
4. Toque em **Echo** de novo no celular: o efeito desliga.
5. Toque em **Desligar tudo**: todos os efeitos do deck atual desligam.
6. Ligue o Echo de novo e arraste o slider **Velocidade** no painel
   Controle do efeito: o eco deve ficar mais rápido/devagar. Arraste
   **Mix** para 0%: o efeito some do som sem desligar.
7. Arraste o **Filtro do deck** para a esquerda: o som fica só graves.
   Toque em **Zerar filtro**: volta ao normal.
8. Toque em **Loop 4**: a música repete 4 batidas. **Sair do loop** volta
   ao normal.
9. Carregue outra música no Deck 2, toque nela e aperte **SYNC** com o
   Deck 1 selecionado: o BPM alinha.

## Efeitos e o VDJScript exato enviado

A lista de efeitos vive em **um só lugar**: o dicionário `EFFECTS` no topo
do `bridge.py`. O app busca essa lista em `/api/effects` e monta a grade
sozinho — para trocar um nome, edite só o `bridge.py`.

Forma usada (documentada nos exemplos oficiais de VDJScript — “Toggle a
specific effect on/off with a button: `effect 'Flanger' active`”):

| Ação | VDJScript enviado |
| ---- | ----------------- |
| Ligar/desligar Echo no Deck 1 | `deck 1 effect 'Echo' active` |
| Ligar/desligar Echo no Deck 2 | `deck 2 effect 'Echo' active` |
| Ligar/desligar Echo no deck ativo | `effect 'Echo' active` |
| Desligar um efeito | `deck 1 effect 'Echo' active off` |
| Desligar tudo (deck atual) | Todos os efeitos encadeados com ` & `, ex.: `deck 1 effect 'Echo' active off & deck 1 effect 'Flanger' active off & …` |
| Knob 1 (Velocidade) do Echo no Deck 1 | `deck 1 effect_slider 'Echo' 1 70%` |
| Knob 2 (Intensidade) do Echo no Deck 1 | `deck 1 effect_slider 'Echo' 2 70%` |
| Knob 3 (Mix) do Echo no Deck 1 | `deck 1 effect_slider 'Echo' 3 70%` |
| Filtro do Deck 1 em 25% | `deck 1 filter 25%` |
| Loop de 4 batidas no Deck 1 | `deck 1 loop 4` |
| Sair do loop no Deck 1 | `deck 1 loop_exit` |
| SYNC no Deck 1 | `deck 1 sync` |

Os knobs (sliders 1, 2 e 3) são os knobs do efeito selecionado no
VirtualDJ — cada efeito usa esses knobs do seu jeito (o nome exato do knob
varia por efeito). No app eles aparecem como Velocidade (knob 1),
Intensidade (knob 2) e Mix (knob 3). Enquanto você arrasta, o app envia no
máximo um comando a cada ~60 ms, mais um ao soltar o dedo.

| Botão no app | Nome enviado ao VirtualDJ |
| ------------ | ------------------------- |
| Echo | `Echo` |
| Flanger | `Flanger` |
| Overloop | `Overloop` |
| Phaser | `Phaser` |
| Roll | `Loop Roll` |
| Beatgrid | `Beat Grid` |
| Backspin | `Backspin` |
| Brake | `Brake` |
| Wah Wah | `WahWah` |
| FlippinDouble | `FlippinDouble` |
| Reverb | `Reverb` |
| Distortion | `Distortion` |

> Atualizado em 2026-12-04: os 12 efeitos agora são todos da lista de
> efeitos padrão do manual do VirtualDJ 8. Saíram Filter, Vocal Remover e
> Bitcrusher — Filter no VDJ é o filtro do deck (verbo `filter`), não um
> efeito de slot, e Bitcrusher não está na lista padrão. Se você tiver
> Vocal Remover ou Bitcrusher como addon, dá pra recolocar em uma linha
> no `EFFECTS` do `bridge.py`.
>
> Atualizado em 2026-12-05 após o primeiro teste real no PC: Echo, Flanger
> e Beatgrid funcionaram. Slicer, FlippinDouble e Wah Wah não ativaram.
> Correção: Wah Wah virou `WahWah` (nome interno do VDJ) e o Slicer foi
> trocado por Overloop — o Slicer só funciona com os botões de pads e
> conflita com o Loop Roll. FlippinDouble tem o nome confirmado no fórum
> oficial e precisa de reteste sozinho, após “Desligar tudo”.

A ponte chama o plugin assim (método GET do NetworkControlPlugin):

```
http://127.0.0.1:8080/execute?script=deck%201%20effect%20%27Echo%27%20active
```

E verifica a conexão com:

```
http://127.0.0.1:8080/query?script=get_clock
```

## Senha do plugin

Se você configurar senha no Network Control, há duas formas de informar:

- **Recomendado:** rode a ponte com `VDJ_PASSWORD=sua-senha` (a senha vai
  no header `Authorization: Bearer …` e nunca aparece nos logs).
- **No app:** preencha a senha em Configurações. Ela é enviada a cada toque
  e **não fica salva** no celular (só host e porta ficam salvos).

## Solução de problemas

| Sintoma | O que verificar |
| ------- | --------------- |
| App mostra **Desconectado** | O VirtualDJ está aberto? O plugin Network Control está ativado no Master Effect → Auto-Start (só instalar não basta)? A porta no plugin é mesmo 8080? Veja o log da ponte no terminal. |
| “VirtualDJ não respondeu” ao tocar | Mesmo que acima. Confira também se outro programa já está usando a porta 8080. |
| Abre no PC mas não no celular | Celular e PC estão na **mesma Wi-Fi** (não no 4G/5G)? Use o IP impresso pela ponte (`http://192.168.x.x:5000`), não `127.0.0.1` no celular. Liberou o firewall do Windows quando perguntou? |
| O efeito não muda no VirtualDJ, mas o app diz OK | O nome do efeito pode ser diferente na sua versão. Veja “Incertezas” abaixo e ajuste o `vdj` no `EFFECTS` do `bridge.py`. Teste primeiro com **Echo** e **Flanger**, que são nativos e confirmados. |
| Atraso ao tocar | Normalmente é instantâneo na rede local. Se houver atraso, aproxime o celular do roteador e feche apps pesados no PC. |
| `python: command not found` | No Windows use `python`, no Mac use `python3`. Se não tiver Python, instale em python.org (marque “Add to PATH”). |

## Limitações conhecidas — leia antes de culpar o app

- **Testado com o VirtualDJ de verdade (05/12).** A ponte e o plugin
  funcionaram no PC do Gabriel e no celular (app mostra Conectado).
  Echo, Flanger e Beatgrid foram confirmados ligando no Deck 1. Slicer,
  FlippinDouble e Wah Wah não ativaram no primeiro teste — ver correção
  acima. Os controles novos da v2 (knobs, filtro, loop e SYNC) ainda não
  foram testados no VirtualDJ real — esse é o próximo passo, no PC dele.
- **Nomes de efeitos (incertezas):**
  - **Beatgrid:** o manual lista `Beatgrid`, mas há relato documentado de
    que o seletor canônico em VDJScript é `Beat Grid` (com espaço) — um
    usuário usa `padfx "Beat Grid" 0.4`. O protótipo usa `Beat Grid`. Se
    não trocar no VDJ, mude para `Beatgrid` no `bridge.py`.
  - Os demais 11 nomes estão na lista de efeitos padrão do manual do
    VirtualDJ 8, então a chance de o primeiro teste falhar por nome
    errado agora é bem menor. Se algum não trocar no VDJ, o ajuste
    continua sendo de uma linha no dicionário `EFFECTS`.
- **Estado dos botões é local.** O botão rosa reflete o último toque no
  celular, não uma consulta ao VirtualDJ. Se você ligar/desligar o efeito
  direto no PC ou na Impulse 200, o celular pode ficar dessincronizado —
  use **Desligar tudo** (que envia `active off` explícito para todos) para
  sincronizar de novo.
- **Knobs do efeito:** Velocidade, Intensidade e Mix são os knobs 1, 2 e 3
  do efeito no VirtualDJ. Cada efeito usa esses knobs do seu jeito — por
  exemplo, no Echo o knob 1 muda o tempo do eco; em outro efeito o mesmo
  knob pode controlar outra coisa. O nome exato do knob varia por efeito,
  então se um slider parecer não fazer nada naquele efeito, é o efeito
  que não usa aquele knob.
- **Só funciona na rede local.** O app não passa pela internet: é por
  design (latência baixa e nada exposto para fora). Fora de casa, não vai
  funcionar — e nem deve.
- **Deck Ativo** usa o deck selecionado no VirtualDJ no momento do toque.

## Testes feitos (nesta máquina, sem VirtualDJ real)

- `python3 -m py_compile bridge.py` — OK.
- **v2 (2026-12-05):** ponte iniciada com um servidor falso (mock) no lugar
  do VirtualDJ, configurado via `VDJ_PORT` — 42 verificações, 0 falhas:
  - `GET /` serve o `index.html` novo (painéis Controle do efeito, Filtro
    do deck, Loop e SYNC presentes; sem “Slicer”);
  - `GET /api/effects` devolve os 12 efeitos (com Overloop, sem Slicer);
  - `GET /api/status` retorna conectado;
  - cada endpoint novo repassou o script exato ao mock, conferido no log
    do mock, na ordem: `deck 1 effect_slider 'Echo' 1 70%`,
    `effect_slider 'Flanger' 3 25%` (deck ativo, sem prefixo),
    `deck 1 effect_slider 'WahWah' 2 100%`, `deck 1 filter 25%`,
    `deck 2 filter 50%`, `deck 1 loop 4`, `deck 1 loop 8`,
    `deck 2 loop_exit`, `deck 1 sync`, `sync` (deck ativo);
  - `/api/fx` antigo continua igual (`deck 1 effect 'Echo' active` e
    “Desligar tudo” com os 12 efeitos encadeados);
  - entradas inválidas devolvem 400 (deck, slider, valor, beats e efeito)
    e rota desconhecida devolve 404;
  - com o VirtualDJ “desligado” (porta sem nada escutando), a ponte
    devolveu erro 502 claro e **não caiu** (`GET /` e `/api/status`
    continuaram respondendo).
- Não foi testado com o VirtualDJ real — os controles novos da v2 (knobs,
  filtro, loop e SYNC) ainda precisam do teste no PC do Gabriel.
- **v3.1 (2026-12-05):** atualização automática contra um servidor falso
  (mock) no lugar do GitHub, configurado via `UPDATE_BASE_URL` — 12
  verificações, 0 falhas:
  - `GET /api/version` devolve `update_available: true` com a versão
    remota `3.2.0` e `false` quando a remota é igual à local (`3.1.0`);
  - `POST /api/update` baixou os 4 arquivos do mock, substituiu todos e
    devolveu `needs_restart: true`;
  - com um arquivo do mock em falta (404), o `POST /api/update` falhou
    com 502 e **nenhum arquivo foi substituído**;
  - com o servidor de atualização fora do ar, o `GET /api/version`
    devolveu `update_available: false` e a ponte continuou servindo o
    app e o `/api/fx` normalmente;
  - `GET /` serve o `index.html` com o banner de atualização (markup e
    JS presentes).
- Não foi testado com o GitHub real — a primeira atualização de verdade
  vai acontecer quando a v3.1.0 for publicada no repositório.
