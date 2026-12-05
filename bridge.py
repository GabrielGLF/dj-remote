#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DJ Remote — ponte local entre o celular e o VirtualDJ (Pro)
===========================================================

O que isto faz
--------------
Serve a página do app (index.html) na rede local e repassa cada toque
no celular para o VirtualDJ através do plugin oficial NetworkControlPlugin
(HTTP), usando VDJScript.

    Celular (http://<IP-do-PC>:5000)  --Wi-Fi-->  bridge.py  --HTTP 127.0.0.1:8080-->
    NetworkControlPlugin  -->  VirtualDJ executa o VDJScript

Só usa a biblioteca padrão do Python. Funciona no Windows e no Mac.

Como rodar
----------
    python3 bridge.py          (Mac / Linux)
    python bridge.py           (Windows)

Configuração por variáveis de ambiente:
    VDJ_HOST      host do VirtualDJ (padrão: 127.0.0.1)
    VDJ_PORT      porta do NetworkControlPlugin (padrão: 8080)
    VDJ_PASSWORD  senha do plugin, se configurada (opcional; nunca é impressa nos logs)
    BRIDGE_PORT   porta desta ponte / do app no celular (padrão: 5000)

Endpoints
---------
    GET  /                -> index.html (o app)
    GET  /api/effects     -> lista de efeitos (fonte única da verdade; o app monta a grade a partir daqui)
    GET  /api/status      -> {connected: true/false} (consulta o VDJ com /query?script=get_clock)
    GET  /api/version     -> {version} (versão desta ponte)
    GET  /api/update/check -> {update_available, current, latest} (consulta o GitHub)
    POST /api/update      -> baixa a versão nova do GitHub e troca os arquivos
    POST /api/fx          -> JSON {deck: "1"|"2"|"active", effect: "echo", action: "toggle"}
                             ou {deck: "1"|"2"|"active", action: "all_off"}
                             Opcional, por requisição: {vdj_host, vdj_port, vdj_password}
    POST /api/param       -> JSON {deck, effect, slider: 1|2|3, value: 0-100}
                             (knobs do efeito: velocidade / intensidade / mix)
    POST /api/filter      -> JSON {deck, value: 0-100} (filtro do deck)
    POST /api/loop        -> JSON {deck, beats: 1|2|4|8} ou {deck, action: "exit"}
    POST /api/sync        -> JSON {deck} (sincroniza o BPM do deck)

Atualização automática (v3.1)
-----------------------------
A ponte consulta o repositório público do Gabriel no GitHub
(https://github.com/GabrielGLF/dj-remote, branch main) ao ligar e o app
mostra um aviso com botão "Atualizar agora" quando há versão nova. A
atualização baixa bridge.py, index.html e version.json de
raw.githubusercontent.com, valida o bridge.py novo (precisa compilar) e
guarda backup dos arquivos antigos como *.bak. O index.html novo vale na
hora; o bridge.py novo só vale depois de reiniciar a ponte (Ctrl+C e
`python bridge.py` de novo). Sem internet, a verificação só é ignorada —
o app continua funcionando normal. Para testes locais, dá para apontar
para outro servidor com DJ_REMOTE_UPDATE_BASE=http://127.0.0.1:8000.
    GET  /api/version     -> {local, remote, update_available} (consulta o GitHub)
    POST /api/update      -> baixa a versão nova do GitHub; pede reinício da ponte

Atualizações automáticas (v3.1)
--------------------------------
O projeto mora em https://github.com/GabrielGLF/dj-remote (branch main).
Na inicialização a ponte consulta o version.json de lá; se houver versão
maior que APP_VERSION, o app mostra um banner e o botão "Atualizar agora"
baixa os arquivos novos (POST /api/update). Sem internet, tudo funciona
como antes — a consulta falha em silêncio e nunca trava a ponte.

VDJScript usado (forma documentada — ver README.md)
----------------------------------------------------
Liga/desliga um efeito (toggle):
    deck 1 effect 'Echo' active
    deck 2 effect 'Echo' active
    effect 'Echo' active            (deck ativo — sem prefixo de deck)

Desliga um efeito específico:
    deck 1 effect 'Echo' active off

"Desligar tudo" envia um único script com todos os efeitos encadeados por " & ":
    deck 1 effect 'Echo' active off & deck 1 effect 'Flanger' active off & ...

A forma `effect '<nome>' active` (com `active on` / `active off`) é o padrão
documentado nos exemplos oficiais de VDJScript ("Toggle a specific effect
on/off with a button: effect 'Flanger' active"). O prefixo `deck 1` / `deck 2`
é a sintaxe documentada para escolher o deck (`deck` aceita 1, 2, left, right,
active, etc.). Não foi inventado nenhum verbo novo.

Novos controles (v2, mesma forma documentada):
    Knob do efeito:   deck 1 effect_slider 'Echo' 1 70%
                      (`effect_slider '<nome>' <knob 1-3> <valor 0-100%>`)
    Filtro do deck:   deck 1 filter 50%    (0% só graves, 50% neutro, 100% só agudos)
    Loop:             deck 1 loop 4        (loop de N batidas)
    Sair do loop:     deck 1 loop_exit
    Sync:             deck 1 sync
"""

import json
import os
import socket
import threading
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

VDJ_HOST = os.environ.get("VDJ_HOST", "127.0.0.1")
VDJ_PORT = int(os.environ.get("VDJ_PORT", "8080"))
VDJ_PASSWORD = os.environ.get("VDJ_PASSWORD", "")
BRIDGE_PORT = int(os.environ.get("BRIDGE_PORT", "5000"))

# ---------------------------------------------------------------------------
# VERSÃO E ATUALIZAÇÃO AUTOMÁTICA (GitHub)
# ---------------------------------------------------------------------------
# Aumente VERSION a cada versão publicada no repositório e suba junto um
# version.json com o mesmo número — é ele que a ponte compara.
VERSION = "3.1.0"
UPDATE_OWNER = "GabrielGLF"
UPDATE_REPO = "dj-remote"
UPDATE_BRANCH = "main"
UPDATE_BASE = os.environ.get(
    "DJ_REMOTE_UPDATE_BASE",
    "https://raw.githubusercontent.com/%s/%s/%s"
    % (UPDATE_OWNER, UPDATE_REPO, UPDATE_BRANCH))
UPDATE_FILES = ("bridge.py", "index.html", "version.json")

# ---------------------------------------------------------------------------
# ATUALIZAÇÃO AUTOMÁTICA
# ---------------------------------------------------------------------------
# O projeto mora em https://github.com/GabrielGLF/dj-remote (branch main).
# A ponte consulta o version.json de lá: se houver versão maior que
# APP_VERSION, o app mostra um banner e baixa os arquivos novos com
# POST /api/update. Sem internet, tudo funciona como antes — a consulta
# falha em silêncio e nunca trava a ponte. UPDATE_BASE_URL pode ser
# sobrescrita por variável de ambiente (útil para testes).
APP_VERSION = "3.1.0"
UPDATE_BASE_URL = os.environ.get(
    "UPDATE_BASE_URL", "https://raw.githubusercontent.com/GabrielGLF/dj-remote/main")
UPDATE_FILES = ["bridge.py", "index.html", "README.md", "version.json"]

# ---------------------------------------------------------------------------
# EFEITOS — FONTE ÚNICA DA VERDADE
# ---------------------------------------------------------------------------
# Edite aqui se um nome não existir na sua versão do VirtualDJ: basta trocar
# o valor "vdj" pelo nome exato que aparece na lista de efeitos do VirtualDJ.
# "key"   = identificador usado pelo app (não muda o que o VDJ recebe)
# "label" = nome mostrado no botão do celular
# "vdj"   = nome exato enviado ao VirtualDJ dentro do VDJScript
# "hint"  = descrição curta mostrada no botão
#
# Nomes confirmados na lista de efeitos padrão do VirtualDJ 8 (manual):
#   Echo, Flanger, Beatgrid, Loop Roll, Phaser, Reverb, Slicer, Wah Wah,
#   Brake, Backspin, FlippinDouble, Distortion.
# Atualizado em 2026-12-04: Filter, Vocal Remover e Bitcrusher saíram da
# lista porque NÃO estão na lista de efeitos padrão do manual — "Filter" no
# VDJ é o filtro do deck (verbo `filter`), não um efeito de slot, e
# Bitcrusher não aparece como efeito padrão. No lugar entraram Slicer,
# Wah Wah e FlippinDouble, todos da lista padrão. Se o Gabriel tiver
# Vocal Remover / Bitcrusher como addon, basta recolocar a linha aqui.
# Atenção (ver README.md, seção "Incertezas"):
#   - "Beat Grid": o manual lista "Beatgrid", mas há relato de que o seletor
#     canônico em VDJScript é "Beat Grid" (com espaço) — ex.: um usuário
#     usa `padfx "Beat Grid" 0.4`. Mantido "Beat Grid". Se não trocar no
#     VDJ, tente "Beatgrid".
#   - "WahWah": o manual mostra "Wah Wah", mas o nome interno usado em
#     VDJScript é "WahWah" (sem espaço) — listas de efeitos e mapeamentos
#     do fórum oficial usam "WahWah" / "dsp_wahwah". Corrigido em
#     2026-12-05 após o teste real: "Wah Wah" não ativava.
#   - Slicer saiu em 2026-12-05 após o teste real: ele NÃO funciona com um
#     simples liga/desliga — o Slicer do VDJ só faz som quando se apertam
#     os botões dele (pads), via `effect_button 'slicer' N`, e há um bug
#     antigo documentado: Slicer e Loop Roll não podem ficar ativos juntos
#     no mesmo deck. No lugar entrou "Overloop", da lista padrão do manual.
#   - FlippinDouble: nome confirmado por mapeamentos do fórum oficial
#     (`effect "FlippinDouble" active`). Se não ativar no teste, retestar
#     sozinho após "Desligar tudo" e observar o painel de efeitos do VDJ.
EFFECTS = {
    "echo":          {"label": "Echo",          "vdj": "Echo",          "hint": "Eco com repetição"},
    "flanger":       {"label": "Flanger",       "vdj": "Flanger",       "hint": "Varredura metálica"},
    "overloop":      {"label": "Overloop",      "vdj": "Overloop",      "hint": "Loop com efeito"},
    "phaser":        {"label": "Phaser",        "vdj": "Phaser",        "hint": "Fase / espacial"},
    "roll":          {"label": "Roll",          "vdj": "Loop Roll",     "hint": "Loop Roll"},
    "beatgrid":      {"label": "Beatgrid",      "vdj": "Beat Grid",     "hint": "Efeito beatgrid"},
    "backspin":      {"label": "Backspin",      "vdj": "Backspin",      "hint": "Disco voltando"},
    "brake":         {"label": "Brake",         "vdj": "Brake",         "hint": "Freio de vinil"},
    "wahwah":        {"label": "Wah Wah",       "vdj": "WahWah",        "hint": "Filtro wah"},
    "flippindouble": {"label": "FlippinDouble", "vdj": "FlippinDouble", "hint": "Repete e inverte"},
    "reverb":        {"label": "Reverb",        "vdj": "Reverb",        "hint": "Reverberação"},
    "distortion":    {"label": "Distortion",    "vdj": "Distortion",    "hint": "Distorção"},
}

DECKS = ("1", "2", "active")
ACTIONS = ("toggle", "off", "all_off")
SLIDERS = (1, 2, 3)
LOOP_BEATS = (1, 2, 4, 8)


# ---------------------------------------------------------------------------
# VDJScript
# ---------------------------------------------------------------------------
def _deck_prefix(deck):
    """Deck ativo não leva prefixo: o VDJ aplica no deck selecionado."""
    if deck == "active":
        return ""
    return "deck %s " % deck


def build_script(deck, effect_key, action):
    """Monta o VDJScript de um efeito. Não inventa verbos: só usa
    `effect '<nome>' active` (+ `on`/`off`), com prefixo de deck."""
    name = EFFECTS[effect_key]["vdj"]
    prefix = _deck_prefix(deck)
    if action == "toggle":
        return "%seffect '%s' active" % (prefix, name)
    if action == "off":
        return "%seffect '%s' active off" % (prefix, name)
    raise ValueError("action inválida: %r" % (action,))


def build_all_off_script(deck):
    """Um único script que desliga todos os efeitos do deck."""
    return " & ".join(build_script(deck, key, "off") for key in EFFECTS)


def build_param_script(deck, effect_key, slider, value):
    """Knob do efeito: `deck 1 effect_slider 'Echo' 1 70%`.
    Slider 1 = velocidade, 2 = intensidade, 3 = mix (o nome exato do knob
    varia por efeito; o número é o que o VDJ entende)."""
    name = EFFECTS[effect_key]["vdj"]
    return "%seffect_slider '%s' %d %d%%" % (_deck_prefix(deck), name, slider, value)


def build_filter_script(deck, value):
    """Filtro do deck: `deck 1 filter 50%`.
    0% = só graves (low-pass), 50% = neutro, 100% = só agudos (high-pass)."""
    return "%sfilter %d%%" % (_deck_prefix(deck), value)


def build_loop_script(deck, beats):
    """Loop de N batidas: `deck 1 loop 4`."""
    return "%sloop %d" % (_deck_prefix(deck), beats)


def build_loop_exit_script(deck):
    """Sai do loop: `deck 1 loop_exit`."""
    return "%sloop_exit" % _deck_prefix(deck)


def build_sync_script(deck):
    """Sincroniza o BPM do deck com o outro: `deck 1 sync`."""
    return "%ssync" % _deck_prefix(deck)


# ---------------------------------------------------------------------------
# Validação de entrada (tudo que vem do celular passa por aqui)
# ---------------------------------------------------------------------------
def _parse_deck(body):
    deck = str(body.get("deck", "active"))
    if deck not in DECKS:
        raise ValueError("deck inválido: %r (use 1, 2 ou active)" % deck)
    return deck


def _parse_effect(body):
    effect_key = str(body.get("effect", "")).lower()
    if effect_key not in EFFECTS:
        raise ValueError("efeito desconhecido: %r" % body.get("effect"))
    return effect_key


def _parse_int(body, field, minimum, maximum, allowed=None):
    raw = body.get(field)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        raise ValueError("%s inválido: %r" % (field, raw))
    if allowed is not None:
        if value not in allowed:
            raise ValueError("%s inválido: %r (use %s)"
                             % (field, value, ", ".join(str(a) for a in allowed)))
    elif not minimum <= value <= maximum:
        raise ValueError("%s fora do intervalo: %r (use %d-%d)"
                         % (field, value, minimum, maximum))
    return value


# ---------------------------------------------------------------------------
# Comunicação com o VirtualDJ (NetworkControlPlugin, via HTTP)
# ---------------------------------------------------------------------------
class VDJError(Exception):
    """O VirtualDJ não respondeu ou devolveu erro HTTP."""


def vdj_request(endpoint, script, host, port, password, timeout=3.0):
    """Chama /execute ou /query do NetworkControlPlugin e devolve
    (http_status, corpo_texto). Levanta VDJError se o VDJ não responder."""
    params = {"script": script}
    url = "http://%s:%d/%s?%s" % (host, port, endpoint, urllib.parse.urlencode(params))
    req = urllib.request.Request(url, method="GET")
    if password:
        # A senha pode ir no header Authorization (o plugin também aceita
        # ?bearer= na URL; o header evita que ela apareça nos logs de URL).
        req.add_header("Authorization", "Bearer %s" % password)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        raise VDJError("VirtualDJ respondeu HTTP %d" % exc.code)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise VDJError("não foi possível falar com o VirtualDJ em %s:%d (%s)"
                       % (host, port, exc))


def resolve_vdj_target(body):
    """Destino do VDJ desta requisição: env vars, ou override enviado pelo
    app (configurações salvas no celular). Valida antes de usar."""
    host = VDJ_HOST
    port = VDJ_PORT
    password = VDJ_PASSWORD
    if isinstance(body, dict):
        override_host = body.get("vdj_host")
        if isinstance(override_host, str) and override_host.strip():
            host = override_host.strip()
        override_port = body.get("vdj_port")
        if override_port not in (None, ""):
            try:
                port = int(override_port)
            except (TypeError, ValueError):
                raise ValueError("vdj_port inválido: %r" % (override_port,))
            if not 1 <= port <= 65535:
                raise ValueError("vdj_port fora do intervalo: %d" % port)
        override_password = body.get("vdj_password")
        if isinstance(override_password, str) and override_password:
            password = override_password
    return host, port, password


# ---------------------------------------------------------------------------
# Atualização automática a partir do GitHub (só leitura, repositório público)
# ---------------------------------------------------------------------------
def _parse_version(text):
    """'3.1.0' -> (3, 1, 0). Versão inválida vira (0,) e nunca ganha."""
    try:
        return tuple(int(p) for p in str(text).strip().split("."))
    except (TypeError, ValueError):
        return (0,)


def _fetch_update_file(name, timeout=5.0):
    """Baixa um arquivo do repositório e devolve os bytes. Levanta
    UpdateError se não houver internet ou o arquivo não existir."""
    url = "%s/%s" % (UPDATE_BASE.rstrip("/"), name)
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                raise UpdateError("GitHub respondeu HTTP %d para %s" % (resp.status, name))
            return resp.read()
    except UpdateError:
        raise
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        raise UpdateError("não foi possível baixar %s (%s)" % (name, exc))


class UpdateError(Exception):
    """A verificação ou o download da atualização falhou (sem internet,
    repositório ainda não criado, etc.). Não é erro do app em si."""


def check_update(timeout=5.0):
    """Consulta version.json no GitHub e compara com VERSION.
    Nunca levanta exceção: sem internet, devolve update_available=False
    com o motivo em 'error'."""
    try:
        raw = _fetch_update_file("version.json", timeout=timeout)
        manifest = json.loads(raw.decode("utf-8"))
        latest = str(manifest.get("version", "")).strip()
    except UpdateError as exc:
        return {"ok": True, "update_available": False, "current": VERSION,
                "latest": None, "error": str(exc)}
    except (ValueError, UnicodeDecodeError):
        return {"ok": True, "update_available": False, "current": VERSION,
                "latest": None, "error": "version.json inválido no GitHub"}
    if not latest:
        return {"ok": True, "update_available": False, "current": VERSION,
                "latest": None, "error": "version.json sem versão"}
    return {"ok": True,
            "update_available": _parse_version(latest) > _parse_version(VERSION),
            "current": VERSION, "latest": latest}


def apply_update(timeout=10.0):
    """Baixa bridge.py, index.html e version.json do GitHub, valida e troca
    os arquivos locais, guardando backup *.bak dos antigos. O bridge.py
    novo só passa a valer quando a ponte for reiniciada. Levanta
    UpdateError se algo falhar — nesse caso nenhum arquivo é trocado."""
    info = check_update(timeout=timeout)
    if info.get("error"):
        raise UpdateError(info["error"])
    if not info.get("update_available"):
        return {"ok": True, "updated": False, "current": VERSION,
                "latest": info.get("latest"),
                "message": "você já está na versão mais recente"}
    downloaded = {}
    for name in UPDATE_FILES:
        downloaded[name] = _fetch_update_file(name, timeout=timeout)
    # Validação antes de trocar qualquer arquivo.
    if not downloaded["index.html"].strip().lower().endswith(b"</html>"):
        raise UpdateError("index.html baixado parece incompleto")
    import py_compile
    import tempfile
    with tempfile.NamedTemporaryFile("wb", suffix=".py", delete=False) as tmp:
        tmp.write(downloaded["bridge.py"])
        tmp_path = tmp.name
    try:
        py_compile.compile(tmp_path, doraise=True)
    except py_compile.PyCompileError as exc:
        raise UpdateError("bridge.py baixado não compila: %s" % exc)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
    updated = []
    for name in UPDATE_FILES:
        path = os.path.join(BASE_DIR, name)
        try:
            if os.path.exists(path):
                os.replace(path, path + ".bak")
        except OSError as exc:
            raise UpdateError("não consegui guardar backup de %s (%s)" % (name, exc))
        with open(path, "wb") as fh:
            fh.write(downloaded[name])
        updated.append(name)
    log("atualização aplicada: %s -> %s (%s)"
        % (VERSION, info["latest"], ", ".join(updated)))
    return {"ok": True, "updated": True, "current": VERSION,
            "latest": info["latest"], "files": updated,
            "message": "atualizado para %s. Reinicie a ponte para aplicar "
                       "o bridge.py novo (Ctrl+C e python bridge.py de novo); "
                       "o app novo já vale ao recarregar a página."
                       % info["latest"]}


# ---------------------------------------------------------------------------
# Atualização automática (consulta o version.json do repositório)
# ---------------------------------------------------------------------------
def _parse_version(text):
    """'3.1.0' -> (3, 1, 0). Devolve None se não for um número pontilhado."""
    try:
        parts = [int(p) for p in str(text).strip().split(".")]
    except (TypeError, ValueError):
        return None
    if not parts:
        return None
    return tuple(parts)


def check_update():
    """Consulta a versão remota no GitHub.
    Devolve (versao_remota_ou_None, tem_atualizacao).
    Qualquer falha (sem internet, timeout, JSON inválido) falha em
    silêncio: devolve (None, False) — o app continua funcionando normal."""
    try:
        req = urllib.request.Request(UPDATE_BASE_URL + "/version.json", method="GET")
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        remote = str(data.get("version", "")).strip()
        remote_tuple = _parse_version(remote)
        local_tuple = _parse_version(APP_VERSION)
        if remote_tuple is None or local_tuple is None:
            return None, False
        return remote, remote_tuple > local_tuple
    except Exception:
        return None, False


def download_update():
    """Baixa todos os arquivos de UPDATE_FILES para arquivos temporários e,
    só se TODOS baixarem, substitui os originais com os.replace.
    Substituir o bridge.py em execução é seguro: o Python já leu o arquivo
    para a memória, e o código novo só entra na próxima inicialização.
    Devolve (ok, arquivos_atualizados, detalhe_do_erro)."""
    downloaded = []
    try:
        for name in UPDATE_FILES:
            url = UPDATE_BASE_URL + "/" + name
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=10) as resp:
                content = resp.read()
            tmp_path = os.path.join(BASE_DIR, name + ".tmp")
            with open(tmp_path, "wb") as fh:
                fh.write(content)
            downloaded.append((name, tmp_path))
    except Exception as exc:
        # Falhou no meio: apaga os temporários e não substitui NADA.
        for _, tmp_path in downloaded:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        return False, [], str(exc)
    for name, tmp_path in downloaded:
        os.replace(tmp_path, os.path.join(BASE_DIR, name))
    return True, [name for name, _ in downloaded], ""


# ---------------------------------------------------------------------------
# Servidor HTTP da ponte
# ---------------------------------------------------------------------------
def log(message):
    now = datetime.now().strftime("%H:%M:%S")
    print("[%s] %s" % (now, message), flush=True)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    # -- utilidades ------------------------------------------------------
    def _send_json(self, status, payload):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, path, content_type):
        try:
            with open(path, "rb") as fh:
                data = fh.read()
        except OSError:
            self._send_json(404, {"ok": False, "error": "arquivo não encontrado"})
            return
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _read_json_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            body = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ValueError("corpo JSON inválido")
        if not isinstance(body, dict):
            raise ValueError("o corpo precisa ser um objeto JSON")
        return body

    def log_message(self, fmt, *args):  # silencia o log padrão do http.server
        pass

    # -- rotas -----------------------------------------------------------
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            self._send_file(os.path.join(BASE_DIR, "index.html"),
                            "text/html; charset=utf-8")
        elif path == "/api/effects":
            effects = [
                {"key": key, "label": info["label"],
                 "vdj": info["vdj"], "hint": info["hint"]}
                for key, info in EFFECTS.items()
            ]
            self._send_json(200, {"ok": True, "effects": effects})
        elif path == "/api/version":
            remote, available = check_update()
            self._send_json(200, {"ok": True, "local": APP_VERSION,
                                  "remote": remote, "update_available": available})
        elif path == "/api/status":
            try:
                status, body = vdj_request("query", "get_clock",
                                           VDJ_HOST, VDJ_PORT, VDJ_PASSWORD)
                log("status: VirtualDJ respondeu HTTP %d" % status)
                self._send_json(200, {"ok": True, "connected": True,
                                      "vdj_status": status,
                                      "vdj_response": body.strip()[:200]})
            except VDJError as exc:
                log("status: VirtualDJ offline (%s)" % exc)
                self._send_json(200, {"ok": True, "connected": False,
                                      "error": str(exc)})
        elif path == "/api/version":
            self._send_json(200, {"ok": True, "version": VERSION,
                                  "repo": "%s/%s" % (UPDATE_OWNER, UPDATE_REPO)})
        elif path == "/api/update/check":
            self._send_json(200, check_update())
        else:
            self._send_json(404, {"ok": False, "error": "rota não encontrada: %s" % path})

    def _execute(self, script, label, host, port, password):
        """Envia um script ao VirtualDJ e devolve (http_status, payload).
        Mesmo formato de resposta em todas as rotas POST: {ok, script, ...}."""
        log("CMD %s -> VDJ %s:%d script=%r" % (label, host, port, script))
        try:
            status, vdj_body = vdj_request("execute", script, host, port, password)
        except VDJError as exc:
            log("CMD FALHOU: %s" % exc)
            return 502, {
                "ok": False,
                "error": "VirtualDJ não respondeu. Verifique se o VirtualDJ está aberto, "
                         "se o plugin Network Control está ativado e se a porta está certa "
                         "(atual: %s:%d). Detalhe: %s" % (host, port, exc),
                "script": script,
            }
        log("CMD OK: VirtualDJ respondeu HTTP %d" % status)
        return 200, {"ok": True, "script": script,
                     "vdj_status": status,
                     "vdj_response": vdj_body.strip()[:200]}

    def _fx_command(self, body, deck):
        """Resolve /api/fx -> (script, label). Levanta ValueError se inválido."""
        action = str(body.get("action", "toggle"))
        if action not in ACTIONS:
            raise ValueError("action inválida: %r" % action)
        if action == "all_off":
            return build_all_off_script(deck), "desligar tudo"
        effect_key = _parse_effect(body)
        return build_script(deck, effect_key, action), "efeito %s (%s)" % (effect_key, action)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path
        if route not in ("/api/fx", "/api/param", "/api/filter",
                         "/api/loop", "/api/sync", "/api/update"):
            self._send_json(404, {"ok": False, "error": "rota não encontrada"})
            return
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return
        if route == "/api/update":
            # Atualização não usa deck nem VirtualDJ: baixa os arquivos novos
            # do repositório e pede reinício da ponte.
            ok, updated, error = download_update()
            if ok:
                log("UPDATE: arquivos atualizados: %s — reinicie a ponte (Ctrl+C + python bridge.py)"
                    % ", ".join(updated))
                self._send_json(200, {"ok": True, "updated": updated,
                                      "needs_restart": True})
            else:
                log("UPDATE FALHOU: %s" % error)
                self._send_json(502, {"ok": False,
                                      "error": "Não foi possível baixar a atualização: %s" % error})
            return
        try:
            host, port, password = resolve_vdj_target(body)
            deck = _parse_deck(body)
            if route == "/api/fx":
                script, label = self._fx_command(body, deck)
            elif route == "/api/param":
                effect_key = _parse_effect(body)
                slider = _parse_int(body, "slider", 1, 3)
                value = _parse_int(body, "value", 0, 100)
                script = build_param_script(deck, effect_key, slider, value)
                label = "param %s knob %d = %d%%" % (effect_key, slider, value)
            elif route == "/api/filter":
                value = _parse_int(body, "value", 0, 100)
                script = build_filter_script(deck, value)
                label = "filter deck=%s %d%%" % (deck, value)
            elif route == "/api/loop":
                if str(body.get("action", "")).lower() == "exit":
                    script = build_loop_exit_script(deck)
                    label = "loop exit deck=%s" % deck
                else:
                    beats = _parse_int(body, "beats", 1, 8, allowed=LOOP_BEATS)
                    script = build_loop_script(deck, beats)
                    label = "loop deck=%s %d beats" % (deck, beats)
            elif route == "/api/sync":
                script = build_sync_script(deck)
                label = "sync deck=%s" % deck
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return
        http_status, payload = self._execute(script, label, host, port, password)
        self._send_json(http_status, payload)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------
def get_lan_ip():
    """Descobre o IP do PC na rede local sem enviar nenhum dado."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def _startup_update_check():
    """Roda em thread separada para não atrasar a inicialização: se houver
    versão nova, avisa no terminal (o banner aparece no app)."""
    remote, available = check_update()
    if available:
        print("  >>> Nova versão disponível: %s — atualize pelo app" % remote, flush=True)


def main():
    lan_ip = get_lan_ip()
    server = ThreadingHTTPServer(("0.0.0.0", BRIDGE_PORT), Handler)
    print("=" * 60)
    print("  DJ REMOTE — ponte VirtualDJ")
    print("=" * 60)
    print("  Versão do app:               %s" % APP_VERSION)
    print("  App no celular (mesma Wi-Fi):  http://%s:%d" % (lan_ip, BRIDGE_PORT))
    print("  Neste PC (teste):              http://127.0.0.1:%d" % BRIDGE_PORT)
    print("  VirtualDJ (Network Control):   http://%s:%d" % (VDJ_HOST, VDJ_PORT))
    print("  Senha do plugin:               %s" % ("configurada" if VDJ_PASSWORD else "não configurada"))
    print()
    print("  1) Abra o VirtualDJ e ative o plugin Network Control.")
    print("  2) No celular, abra o endereço acima e toque em um efeito.")
    print("  3) Para parar a ponte: Ctrl+C")
    print("=" * 60, flush=True)
    threading.Thread(target=_startup_update_check, daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nPonte encerrada. Até a próxima sessão!")
        server.shutdown()


if __name__ == "__main__":
    main()
