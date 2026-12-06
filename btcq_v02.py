import hashlib
import secrets
import json
import time
import os
from decimal import Decimal, getcontext

# ==============================================================================
# CONFIGURAÇÕES TRAVADAS (BTCQ v0.2 - AUDITORIA E TESTES INTERATIVOS)
# ==============================================================================
getcontext().prec = 18
TICKER = "BTCQ"
OFERTA_MAXIMA = Decimal("21000000.00000000")
ARQUIVO_REDE = "blockchain_btcq.json"


def sha3_256_bytes(dados: bytes) -> bytes:
    return hashlib.sha3_256(dados).digest()


def sha3_256_hex(dados: str) -> str:
    return hashlib.sha3_256(dados.encode("utf-8")).hexdigest()


# ==============================================================================
# CARTEIRA PÓS-QUÂNTICA COM TRAVA ANTI-REUSO (LAMPORT OTS)
# ==============================================================================
class CarteiraPosQuantica:
    def __init__(self, nome: str):
        self.nome = nome
        self.usada = False  # Trava de auditoria: impede reuso da chave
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
                "BLOQUEIO DE SEGURANÇA: Esta chave Lamport já foi usada! "
                "Gere uma nova carteira (rotação de chave) para manter a segurança pós-quântica."
            )
        hash_msg = sha3_256_bytes(mensagem.encode("utf-8"))
        bits = bin(int.from_bytes(hash_msg, "big"))[2:].zfill(256)
        assinatura = [self.chave_privada[i][int(bit)].hex() for i, bit in enumerate(bits)]
        self.usada = True  # Queima a chave após o uso
        return assinatura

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

    def chave_publica_para_hex(self) -> list:
        return [(p0.hex(), p1.hex()) for p0, p1 in self.chave_publica]


# ==============================================================================
# TRANSAÇÃO E BLOCKCHAIN AUDITÁVEL EM ARQUIVO JSON
# ==============================================================================
class RedeBTCQ:
    def __init__(self):
        self.cadeia = []
        self.saldos = {}
        self.criar_bloco_genese()

    def criar_bloco_genese(self):
        bloco_zero = {
            "indice": 0,
            "timestamp": time.time(),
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
        self.saldos = {"TESOURARIA_INICIAL": OFERTA_MAXIMA}
        self.salvar_em_disco()

    @staticmethod
    def calcular_hash_bloco(bloco: dict) -> str:
        copia = {k: v for k, v in bloco.items() if k != "hash"}
        return sha3_256_hex(json.dumps(copia, sort_keys=True))

    def enviar_transacao(self, carteira_origem: CarteiraPosQuantica, endereco_destino: str, valor_str: str) -> bool:
        valor = Decimal(valor_str).quantize(Decimal("0.00000001"))
        saldo_atual = self.saldos.get(carteira_origem.endereco, Decimal("0.00000000"))

        if valor <= 0:
            print("[ERRO] O valor deve ser maior que zero.")
            return False
        if saldo_atual < valor:
            print(f"[ERRO] Saldo insuficiente. Disponível: {saldo_atual:.8f} {TICKER}")
            return False

        payload = json.dumps({
            "remetente": carteira_origem.endereco,
            "destinatario": endereco_destino,
            "valor": f"{valor:.8f}"
        }, sort_keys=True)

        try:
            assinatura = carteira_origem.assinar(payload)
        except RuntimeError as e:
            print(f"\n[AUDITORIA] {e}")
            return False

        tx = {
            "remetente": carteira_origem.endereco,
            "destinatario": endereco_destino,
            "valor": f"{valor:.8f}",
            "assinatura": assinatura,
            "chave_publica": carteira_origem.chave_publica_para_hex()
        }

        novo_bloco = {
            "indice": len(self.cadeia),
            "timestamp": time.time(),
            "transacoes": [tx],
            "hash_anterior": self.cadeia[-1]["hash"]
        }
        novo_bloco["hash"] = self.calcular_hash_bloco(novo_bloco)

        self.cadeia.append(novo_bloco)
        self.saldos[carteira_origem.endereco] -= valor
        self.saldos[endereco_destino] = self.saldos.get(endereco_destino, Decimal("0.00000000")) + valor
        self.salvar_em_disco()
        print(f"\n[OK] Bloco #{novo_bloco['indice']} gravado e salvo em '{ARQUIVO_REDE}'!")
        return True

    def salvar_em_disco(self):
        with open(ARQUIVO_REDE, "w", encoding="utf-8") as f:
            json.dump(self.cadeia, f, indent=2)

    def auditar_arquivo_em_disco(self) -> bool:
        if not os.path.exists(ARQUIVO_REDE):
            print("[ERRO] Arquivo da blockchain não encontrado.")
            return False

        with open(ARQUIVO_REDE, "r", encoding="utf-8") as f:
            cadeia_disco = json.load(f)

        for i in range(1, len(cadeia_disco)):
            atual = cadeia_disco[i]
            anterior = cadeia_disco[i - 1]

            if atual["hash"] != self.calcular_hash_bloco(atual):
                print(f"[FRAUDE DETECTADA] O conteúdo do Bloco #{i} foi alterado no arquivo!")
                return False
            if atual["hash_anterior"] != anterior["hash"]:
                print(f"[FRAUDE DETECTADA] O encadeamento entre o Bloco #{i-1} e #{i} foi quebrado!")
                return False

            for tx in atual["transacoes"]:
                payload = json.dumps({
                    "remetente": tx["remetente"],
                    "destinatario": tx["destinatario"],
                    "valor": tx["valor"]
                }, sort_keys=True)
                if not CarteiraPosQuantica.verificar_assinatura(payload, tx["assinatura"], tx["chave_publica"]):
                    print(f"[FRAUDE DETECTADA] Assinatura pós-quântica inválida no Bloco #{i}!")
                    return False

        print(f"\n[AUDITORIA APROVADA] Todos os {len(cadeia_disco)} blocos em '{ARQUIVO_REDE}' estão 100% íntegros.")
        return True


# ==============================================================================
# MENU INTERATIVO DE AUDITORIA
# ==============================================================================
def iniciar_auditoria():
    rede = RedeBTCQ()
    carteira_alex = CarteiraPosQuantica("Alexandre")
    carteira_destino = CarteiraPosQuantica("Destino")

    # Alocação inicial de teste para a carteira do Alexandre
    rede.saldos[carteira_alex.endereco] = Decimal("1000.00000000")
    rede.saldos["TESOURARIA_INICIAL"] -= Decimal("1000.00000000")

    while True:
        print("\n" + "=" * 65)
        print(f"   PAINEL DE AUDITORIA {TICKER} v0.2")
        print(f"   Sua Carteira: {carteira_alex.endereco}")
        print(f"   Status Chave: {'QUEIMADA (Gere nova)' if carteira_alex.usada else 'PRONTA PARA 1 USO'}")
        print(f"   Seu Saldo:    {rede.saldos.get(carteira_alex.endereco, 0):.8f} {TICKER}")
        print("=" * 65)
        print("1 - Enviar BTCQ para a carteira Destino")
        print("2 - Testar trava anti-reuso (tentar assinar 2x com a mesma chave)")
        print("3 - Auditar o arquivo 'blockchain_btcq.json' salvo na Área de Trabalho")
        print("4 - Sair")

        opcao = input("\nEscolha uma opção (1 a 4): ").strip()

        if opcao == "1":
            valor = input("Digite o valor em BTCQ para enviar (ex: 25.5): ").strip().replace(",", ".")
            rede.enviar_transacao(carteira_alex, carteira_destino.endereco, valor)
        elif opcao == "2":
            print("\nTentando forçar uma segunda assinatura com a mesma carteira...")
            rede.enviar_transacao(carteira_alex, carteira_destino.endereco, "1.0")
        elif opcao == "3":
            rede.auditar_arquivo_em_disco()
        elif opcao == "4":
            print("Encerrando painel de auditoria BTCQ.")
            break
        else:
            print("Opção inválida. Digite 1, 2, 3 ou 4.")


if __name__ == "__main__":
    iniciar_auditoria()