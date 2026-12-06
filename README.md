# BTCQ — Dinheiro Eletrônico Ponto a Ponto Pós-Quântico (Testnet v0.2)

O **BTCQ** é uma prova de conceito aberta de rede ponto a ponto (P2P) projetada desde o Bloco Gênese com **Criptografia Pós-Quântica (PQC)** baseada em funções de hash (SHA-3 / Keccak-256), criada para mitigar o risco futuro de computadores quânticos sobre assinaturas de curvas elípticas (ECDSA).

## Especificações da Rede (v0.2)
* **Ticker:** `BTCQ`
* **Oferta Máxima:** `21.000.000,00000000 BTCQ` (8 casas decimais)
* **Hash da Blockchain:** `SHA3-256`
* **Assinatura Digital:** Assinatura de Lamport (One-Time Signature) com **trava nativa anti-reuso de chave**
* **Auditoria:** Persistência local em `blockchain_btcq.json` com verificação completa de integridade e assinaturas

## Documentação e Código
* **`whitepaper_btcq_v1.pdf`**: Whitepaper Técnico Oficial (v1.0) com a tese, arquitetura, tokenomics e roadmap.
* **`btcq_v02.py`**: Painel interativo de Testnet Local e Auditoria em Python (sem dependências externas).

## Como testar no seu computador (Windows / Linux / Mac)
Requer apenas **Python 3** instalado:

```bash
python btcq_v02.py
