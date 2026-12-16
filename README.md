> [!NOTE]
> **AI-Generated Content**
>
> **Nota de Transparência:** A estrutura e o código deste repositório foram gerados com o auxílio de Inteligência Artificial e revisados manualmente.

# AI Anki Deck

Cria e exporta a hierarquia de baralhos do Anki usando o AnkiConnect.

Este repositório junta as funções de dois projetos antigos:

| Projeto antigo | Função aqui |
|---|---|
| `AI_Anki_Deck_Creator` | Aba **Importar** |
| `AI_Anki_Collection_Extractor` | Aba **Exportar** |

O programa não cria cards e não apaga, renomeia ou move decks. Ele só garante que os decks informados existam e lê os nomes para exportar.

---

## Interface

A interface é uma página web servida pelo próprio programa, no seu computador ou no container. Ela abre no navegador padrão e pode ser usada no Windows, Linux, macOS e Android.

- **Importar**: cole a lista de decks (`Deck::Subdeck::Folha`). Os decks pai são criados automaticamente. O log mostra `[CRIADO]`, `[JÁ EXISTIA]` e `[ERRO]`.
- **Exportar**: escolha **Exportar tudo** ou **Filtrar**. O resultado aparece em um campo de texto, com botões **Copiar** e **Baixar .txt**.

---

## Requisitos

- **Anki** aberto durante o uso.
- Add-on **AnkiConnect**: no Anki, vá em `Ferramentas → Complementos → Obter complementos…`, cole `2055492159` e reinicie o Anki.
- Uma das opções abaixo para executar: Python 3.10+, Docker ou o executável.

O AnkiConnect escuta em `http://127.0.0.1:8765`. O endereço pode ser alterado na interface.

---

## Executar

### Com Python

```bash
python main.py
```

A interface abre em `http://127.0.0.1:8000/`.

Opções:

```bash
python main.py --no-browser     # não abre o navegador
python main.py --port 9000      # outra porta
python main.py --host 0.0.0.0   # libera o acesso na rede local (celular)
```

### Com Docker (Windows, Linux, macOS)

```bash
docker compose build
docker compose up
```

Depois abra `http://localhost:8000`.

No Windows também há dois atalhos: `Instalar.bat` (uma vez) e `Iniciar.bat` (para usar). No Linux e no macOS use `bash instalar.sh` e `bash iniciar.sh` (os arquivos `.sh` vêm sem permissão de execução).

O Anki continua rodando fora do container. No **Linux**, para o container alcançar o AnkiConnect, abra `Ferramentas → Add-ons → AnkiConnect → Config` e mude `webBindAddress` para `0.0.0.0` (ou para o IP da ponte do Docker, geralmente `172.17.0.1`). Reinicie o Anki.

> O AnkiConnect não tem senha. Prefira o IP da ponte do Docker e não exponha a porta `8765` na rede.

### Executável (.exe e outros)

- **Baixar pronto**: na aba *Releases* do GitHub, quando houver versão publicada.
- **Gerar pelo GitHub**: aba *Actions* → workflow **Build executables** → *Run workflow*. Os executáveis de Windows, Linux e macOS aparecem como artefatos. Uma tag `v1.0.0` publica uma Release.
- **Gerar no seu PC**: `build_windows.bat` (Windows) ou `bash build_linux_mac.sh` (Linux/macOS). O resultado fica em `dist/`.

O executável usa o mesmo servidor local e abre a interface no navegador.

### Android

O Anki do Android (AnkiDroid) não tem AnkiConnect, então a conexão precisa ser feita com o Anki do computador. Duas opções:

1. **Navegador do celular (mais simples):** no computador, rode `python main.py --host 0.0.0.0` (ou `docker compose up`). O programa mostra o endereço da rede local, algo como `http://192.168.0.10:8000/`. Abra esse endereço no navegador do celular na mesma rede Wi-Fi. A interface se adapta à tela do celular.
2. **Rodar no próprio celular (Termux):** passo a passo abaixo.

### Termux (passo a passo)

1. Instale o Termux pela F-Droid: <https://f-droid.org/packages/com.termux/>. A versão da Play Store é antiga e pode falhar.
2. Abra o Termux e atualize os pacotes:

   ```bash
   pkg update -y && pkg upgrade -y
   ```

3. Instale o Python e o Git:

   ```bash
   pkg install python git -y
   ```

4. Baixe o projeto (branch `develop`):

   ```bash
   git clone -b develop https://github.com/danielDL1001/AI_Anki_Deck.git
   cd AI_Anki_Deck
   ```

5. Inicie o programa:

   ```bash
   python main.py
   ```

6. Abra no navegador do celular: `http://127.0.0.1:8000`.

Não feche o Termux enquanto usa o programa. Para evitar que o Android pare o processo, rode antes `termux-wake-lock`.

**Conectar no Anki do computador:** o AnkiConnect fica no PC, não no celular.

- No PC, abra `Ferramentas → Add-ons → AnkiConnect → Config` e mude `webBindAddress` para `0.0.0.0`. Reinicie o Anki.
- No celular, use o mesmo Wi-Fi do PC.
- Na interface, troque o endereço para `http://IP-DO-PC:8765` (exemplo: `http://192.168.0.10:8765`). O IP aparece em `ipconfig` no Windows ou `ip addr` no Linux.
- O Windows pode pedir permissão de firewall para a porta `8765`. Autorize apenas a rede privada.

O AnkiConnect não tem senha. Com `0.0.0.0`, qualquer aparelho da rede pode acessá-lo. Não use isso em rede pública.

Não há APK nativo. A interface é a mesma página web nos quatro sistemas.

---

## Importar

Uma linha por deck, com `::` para hierarquia:

```text
Python
Python::01. Fundamentos
Python::01. Fundamentos::Sintaxe e Indentação
Python::02. Controle
Python::02. Controle::Condicionais
```

Basta informar o deck mais profundo: `A::B::C` cria `A`, `A::B` e `A::B::C`.

Regras:

- Espaços extras no início e no fim são removidos.
- Linhas vazias e duplicatas são ignoradas.
- Linhas inválidas (`A::::B`, `::A`, `A::`) geram aviso e são ignoradas; as outras continuam.
- Rodar de novo com a mesma lista não duplica nada: os decks aparecem como `[JÁ EXISTIA]`.

O botão **Carregar .txt** lê a lista de um arquivo.

## Exportar

- **Exportar tudo**: todos os decks da coleção.
- **Filtrar**: digite um nome, por exemplo `Python`. O programa pega o deck `Python`, todos os subdecks (`Python::...`, em qualquer profundidade) e nada mais. `Python 2` e `Pythonista` ficam de fora.
- O filtro aceita mais de um nome, um por linha. Cada linha é um prefixo.
- A ordem é hierárquica: o pai antes dos filhos, cada grupo junto.
- **Copiar** coloca o texto na área de transferência. **Baixar .txt** grava um arquivo UTF-8, uma entrada por linha, sem cabeçalho.

Exemplo de saída com o filtro `Python`:

```text
Python
Python::01. Fundamentos
Python::01. Fundamentos::Sintaxe e Indentação
Python::02. Controle
Python::02. Controle::Condicionais
```

---

## Testes

```bash
python -m unittest discover -v
```

Os testes não precisam do Anki. Eles usam um AnkiConnect falso.

---

## Estrutura

| Arquivo / pasta | Responsabilidade |
|---|---|
| `main.py` | Inicia o servidor local e abre a interface |
| `server.py` | Servidor HTTP e API JSON (`/api/test`, `/api/import`, `/api/export`) |
| `anki_client.py` | Comunicação HTTP com o AnkiConnect |
| `deck_service.py` | Leitura da entrada, criação de decks, filtro e texto de exportação |
| `web/` | Interface (HTML, CSS e JavaScript) |
| `tests/` | Testes automatizados |
| `Dockerfile`, `compose.yaml` | Execução com Docker |
| `.github/workflows/build.yml` | Gera executáveis para Windows, Linux e macOS |

Ações do AnkiConnect usadas: `version`, `deckNames` e `createDeck`.

---

## Problemas comuns

| Mensagem / sintoma | Solução |
|---|---|
| "Não foi possível conectar ao AnkiConnect…" | Abra o Anki, confirme o AnkiConnect e o endereço (`127.0.0.1:8765`). |
| "Tempo esgotado…" | O Anki pode estar sincronizando ou com um diálogo aberto. Feche o diálogo ou aumente o timeout. |
| "Erro HTTP 403" | Um proxy bloqueia a requisição; use `127.0.0.1:8765`. |
| No Docker, não conecta | No Linux, ajuste `webBindAddress` no AnkiConnect. Use `http://host.docker.internal:8765`. |
| Página não abre | A porta 8000 pode estar em uso; use `--port 9000`. |
| Acento errado no `.txt` | O arquivo é UTF-8; abra no editor com essa codificação. |
