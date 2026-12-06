# BTCQ — Rede Ponto a Ponto e Exchange Pós-Quântica (Testnet v0.3)

O **BTCQ** é um projeto de código aberto de dinheiro eletrônico ponto a ponto (P2P) projetado desde o Bloco Gênese com **Criptografia Pós-Quântica (PQC)** baseada em funções de hash (`SHA3-256`), criado para mitigar o risco futuro de computadores quânticos sobre assinaturas de curvas elípticas (`ECDSA`).

## Acesse o Ecossistema ao Vivo
* **Site Oficial:** [autonomiaprodutiva-provareal.github.io/btcq-pos-quantico](https://autonomiaprodutiva-provareal.github.io/btcq-pos-quantico/)
* **Exchange Interativa (Testnet):** [Abrir BTCQ Exchange](https://autonomiaprodutiva-provareal.github.io/btcq-pos-quantico/exchange.html)
* **Whitepaper Técnico (v1.0):** `Whitepaper Oficial BTCQ v1.0.pdf` (disponível neste repositório)

## Especificações da Rede
* **Ticker:** `BTCQ`
* **Oferta Máxima:** `21.000.000,00000000 BTCQ` (8 casas decimais)
* **Hash da Blockchain:** `SHA3-256` (Keccak-256)
* **Assinatura Digital:** Assinatura de Lamport (One-Time Signature) com **trava nativa anti-reuso de chave**
* **Rede Distribuída (v0.3):** Comunicação P2P entre múltiplos nós com validação independente de blocos e assinaturas pós-quânticas

## Como testar a Rede P2P no seu computador (Windows / Linux / Mac)
Requer apenas **Python 3** instalado (sem bibliotecas externas). Abra **dois terminais** na pasta do projeto:

**Terminal 1 (Nó 1 — Porta 5001):**
```bash
python btcq_p2p_v03.py 5001
