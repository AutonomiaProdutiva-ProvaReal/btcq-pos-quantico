import hashlib
import secrets
import json
import time
import sys
import threading
import urllib.request
from http.server import HTTPServer, BaseHTTPRequestHandler
from decimal import Decimal, getcontext

# ==============================================================================
# CONFIGURAÇÕES TRAVADAS (BTCQ v0.3 - REDE P2P DISTRIBUÍDA)
# ==============================================================================
getcontext().prec = 18
TICKER = "BTCQ"
OFERTA_MAXIMA = Decimal("21000000.00000000")


def sha3_256_bytes(dados: bytes) -> bytes:
    return hashlib.sha3_256(dados).digest()


def sha3_256_hex(dados: str) -> str:
    return hashlib.sha3_256(dados.encode("utf-8")).hexdigest()


# ==============================================================================
# CARTEIRA PÓS-QUÂNTICA (LAMPORT OTS COM TRAVA ANTI-REUSO)
# ==============================================================================
class CarteiraPosQuantica:
    def __init__(self):
        self.usada = False
        self.chave_privada = [
            (secrets.token_bytes(32), secrets.token_bytes(32))
            for _ in range(256)
        ]
        self.chave_publica = [
            (sha3_256_bytes(p0), sha3_256_bytes(p1))
            for p0, p1 in self.chave_privada
        ]
        concat_pub = b"".join(p0 + p1 for p0, p1 in self.chave_publica)
        self.endereco = f"BTCQ1{sha3_256_bytes(concat_pub).hex()[:34]}"

    def assinar(self, mensagem: str) -> list:
        if self.usada:
            raise RuntimeError(
                "CHAVE QUEIMADA: Esta chave Lamport já foi usada. "
                "Use a opção 3 para gerar uma nova carteira (rotação de chave)."
            )
        hash_msg = sha3_256_bytes(mensagem.encode("utf-8"))
        bits = bin(int.from_bytes(hash_msg, "big"))[2:].zfill(256)
        assinatura = [self.chave_privada[i][int(bit)].hex() for i, bit in enumerate(bits)]
        self.usada = True
        return assinatura

    def chave_publica_para_hex(self) -> list:
        return [(p0.hex(), p1.hex()) for p0, p1 in self.chave_publica]

    @staticmethod
    def verificar_assinatura(mensagem: str, assinatura: list, chave_publica_hex: list) -> bool:
        if len(assinatura) != 256 or len(chave_publica_hex) != 256:
            return False
        hash_msg = sha3_256_bytes(mensagem.encode("utf-8"))
        bits = bin(int.from_bytes(hash_msg, "big"))[2:].zfill(256)
        for i, bit in enumerate(bits):
            frag_bytes = bytes.fromhex(assinatura[i])
            pub_esperada = bytes.fromhex(chave_publica_hex[i][int(bit)])
            if sha3_256_bytes(frag_bytes) != pub_esperada:
                return False
        return True


# ==============================================================================
# NÓ P2P DA BLOCKCHAIN BTCQ
# ==============================================================================
class NoBTCQ:
    def __init__(self, porta: int):
        self.porta = porta
        self.peers = set()
        self.cadeia = []
        self.carteira = CarteiraPosQuantica()
        self.criar_bloco_genese()

    def criar_bloco_genese(self):
        # Timestamp fixo garante que todos os nós tenham exatamente o mesmo Bloco Gênese
        bloco_zero = {
            "indice": 0,
            "timestamp": 1700000000.0,
            "transacoes": [{
                "remetente": "GENESE",
                "destinatario": "TESOURARIA_INICIAL",
                "valor": f"{OFERTA_MAXIMA:.8f}",
                "assinatura": None,
                "chave_publica": None
            }],
            "hash_anterior": "0" * 64
        }
        bloco_zero["hash"] = self.calcular_hash_bloco(bloco_zero)
        self.cadeia = [bloco_zero]

    @staticmethod
    def calcular_hash_bloco(bloco: dict) -> str:
        copia = {k: v for k, v in bloco.items() if k != "hash"}
        return sha3_256_hex(json.dumps(copia, sort_keys=True))

    def validar_bloco_recebido(self, bloco: dict) -> bool:
        ultimo = self.cadeia[-1]
        if bloco["indice"] != ultimo["indice"] + 1:
            return False
        if bloco["hash_anterior"] != ultimo["hash"]:
            return False
        if bloco["hash"] != self.calcular_hash_bloco(bloco):
            return False

        for tx in bloco["transacoes"]:
            payload = json.dumps({
                "remetente": tx["remetente"],
                "destinatario": tx["destinatario"],
                "valor": tx["valor"]
            }, sort_keys=True)
            if not CarteiraPosQuantica.verificar_assinatura(
                payload, tx["assinatura"], tx["chave_publica"]
            ):
                return False
        return True

    def criar_e_transmitir_transacao(self, destino: str, valor_str: str):
        valor = Decimal(valor_str).quantize(Decimal("0.00000001"))
        if valor <= 0:
            print("[ERRO] O valor deve ser maior que zero.")
            return

        payload = json.dumps({
            "remetente": self.carteira.endereco,
            "destinatario": destino,
            "valor": f"{valor:.8f}"
        }, sort_keys=True)

        try:
            assinatura = self.carteira.assinar(payload)
        except RuntimeError as e:
            print(f"\n[AUDITORIA] {e}")
            return

        tx = {
            "remetente": self.carteira.endereco,
            "destinatario": destino,
            "valor": f"{valor:.8f}",
            "assinatura": assinatura,
            "chave_publica": self.carteira.chave_publica_para_hex()
        }

        novo_bloco = {
            "indice": len(self.cadeia),
            "timestamp": time.time(),
            "transacoes": [tx],
            "hash_anterior": self.cadeia[-1]["hash"]
        }
        novo_bloco["hash"] = self.calcular_hash_bloco(novo_bloco)
        self.cadeia.append(novo_bloco)

        print(f"\n[OK] Bloco #{novo_bloco['indice']} assinado e gravado localmente!")
        print(f"     Hash SHA-3: {novo_bloco['hash'][:24]}...")

        if not self.peers:
            print("     (Nenhum outro nó conectado ainda para transmitir.)")
            return

        for peer_porta in list(self.peers):
            self.enviar_http(peer_porta, "/novo_bloco", novo_bloco)

    def conectar_peer(self, peer_porta: int):
        if peer_porta == self.porta:
            return
        self.peers.add(peer_porta)
        ok = self.enviar_http(peer_porta, "/registrar_peer", {"porta": self.porta})
        if ok:
            print(f"\n[REDE P2P] Conectado com sucesso ao Nó na porta {peer_porta}!")
        else:
            print(f"\n[AVISO] Não foi possível alcançar a porta {peer_porta}. Verifique se o Nó 1 está aberto.")

    @staticmethod
    def enviar_http(porta_destino: int, rota: str, dados: dict) -> bool:
        url = f"http://127.0.0.1:{porta_destino}{rota}"
        corpo = json.dumps(dados).encode("utf-8")
        req = urllib.request.Request(
            url, data=corpo, headers={"Content-Type": "application/json"}, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                return resp.status == 200
        except Exception:
            return False


# ==============================================================================
# SERVIDOR HTTP INTERNO PARA COMUNICAÇÃO P2P
# ==============================================================================
def iniciar_servidor_p2p(no: NoBTCQ):
    class HandlerP2P(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass  # Mantém o terminal limpo

        def do_POST(self):
            tamanho = int(self.headers.get("Content-Length", 0))
            dados = json.loads(self.rfile.read(tamanho).decode("utf-8"))

            if self.path == "/registrar_peer":
                porta_remota = int(dados["porta"])
                no.peers.add(porta_remota)
                print(f"\n\n[REDE P2P] Novo computador conectado! Nó na porta {porta_remota} entrou na rede.")
                self.send_response(200)
                self.end_headers()

            elif self.path == "/novo_bloco":
                if no.validar_bloco_recebido(dados):
                    no.cadeia.append(dados)
                    tx = dados["transacoes"][0]
                    print(f"\n\n[REDE P2P] BLOCO #{dados['indice']} RECEBIDO E APROVADO NA AUDITORIA!")
                    print(f"           Valor: {tx['valor']} {TICKER} | Assinatura Pós-Quântica: VÁLIDA")
                    print(f"           Hash SHA-3: {dados['hash'][:24]}...")
                    self.send_response(200)
                    self.end_headers()
                else:
                    print("\n\n[REDE P2P] ALERTA: Bloco recebido foi REJEITADO (assinatura ou hash inválido)!")
                    self.send_response(400)
                    self.end_headers()

    servidor = HTTPServer(("127.0.0.1", no.porta), HandlerP2P)
    thread = threading.Thread(target=servidor.serve_forever, daemon=True)
    thread.start()


# ==============================================================================
# MENU INTERATIVO DO NÓ
# ==============================================================================
def main():
    if len(sys.argv) < 2:
        print("Uso: python btcq_p2p_v03.py <PORTA_LOCAL> [PORTA_DO_NO_CONECTADO]")
        print("Exemplo Nó 1: python btcq_p2p_v03.py 5001")
        print("Exemplo Nó 2: python btcq_p2p_v03.py 5002 5001")
        return

    porta_local = int(sys.argv[1])
    no = NoBTCQ(porta_local)
    iniciar_servidor_p2p(no)

    print("=" * 65)
    print(f"   NÓ {TICKER} P2P v0.3 ONLINE NA PORTA {porta_local}")
    print(f"   Carteira Local: {no.carteira.endereco}")
    print("=" * 65)

    if len(sys.argv) >= 3:
        porta_peer = int(sys.argv[2])
        no.conectar_peer(porta_peer)

    while True:
        print(f"\n--- MENU DO NÓ (PORTA {no.porta}) ---")
        print("1 - Enviar BTCQ pela rede P2P (transmite para os outros nós)")
        print("2 - Ver status da rede (nós conectados e total de blocos)")
        print("3 - Gerar nova carteira PQ (rotação de chave)")
        print("4 - Sair")

        opcao = input("Escolha (1 a 4): ").strip()

        if opcao == "1":
            valor = input("Valor em BTCQ para enviar (ex: 10): ").strip().replace(",", ".")
            no.criar_e_transmitir_transacao("BTCQ1_DESTINO_REDE_P2P", valor)
        elif opcao == "2":
            print(f"\n[STATUS] Porta: {no.porta} | Nós conectados: {list(no.peers)} | Blocos na cadeia: {len(no.cadeia)}")
            print(f"         Status da Chave: {'QUEIMADA (Use opção 3)' if no.carteira.usada else 'ATIVA'}")
        elif opcao == "3":
            no.carteira = CarteiraPosQuantica()
            print(f"\n[OK] Nova carteira pós-quântica gerada: {no.carteira.endereco}")
        elif opcao == "4":
            print("Encerrando nó P2P.")
            break
        else:
            print("Opção inválida.")


if __name__ == "__main__":
    main()