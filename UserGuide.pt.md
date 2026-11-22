# Memex · Guia do usuário (Português, v0.9.57)

[简体中文](UserGuide.zh-CN.md) | [English](UserGuide.en.md) | [Español](UserGuide.es.md) | **Português** | [हिन्दी](UserGuide.hi.md)

Buscador **local-first** para Windows: busca **nomes de arquivo** e **texto dentro de documentos** ao mesmo tempo. Sem conta. Indexação, análise e OCR rodam na sua máquina; as únicas conexões são a verificação de atualizações, relatórios de erro desidentificados e a tradução que você acionar.

## Instalação

Execute `Memex-Setup-vX.Y.Z.exe` (cerca de 93 MB). Instalado, ocupa cerca de 255 MB.

- Escolha a pasta de instalação (padrão `%LOCALAPPDATA%\Memex\App`).
- Escolha o **idioma do app** (简体中文 / English / Español / Português / हिन्दी).
- Não precisa de administrador. Um atalho é criado na área de trabalho.

Não há assinatura de código, então o SmartScreen pode mostrar “O Windows protegeu o seu PC”. Clique em **Mais informações → Executar assim mesmo**. Isso é esperado, não é malware.

## Primeira execução

Ele começa a indexar Área de Trabalho / Documentos / Downloads e continua em segundo plano. **A busca por nome fica disponível em segundos**; o texto entra conforme é lido. Fechar a janela apenas a esconde na bandeja; para sair, use o menu da bandeja.

Para escolher suas pastas: **Ajustes → Escopo do índice → Adicionar pasta**, depois **Atualizar escopo atual**.

## Buscar

Digite um nome de arquivo, de pasta ou uma palavra dentro de um documento. Os resultados aparecem enquanto você digita (cerca de 0,18 s após parar).

| Você digita | Você obtém |
|---|---|
| `微信` | arquivos/pastas com esse nome e documentos que o contêm |
| `ext:pdf 合同` | somente PDF |
| `size:>10m` | arquivos acima de 10 MB (também `1k-2m`) |
| `dm:7d` | modificados nos últimos 7 dias (`2w`, `1m`) |
| `-草稿` | exclui o que tiver essa palavra no caminho |
| `projetos/` | somente essa pasta (barra no fim) |
| `content:发票` | só texto de documentos, ignora nomes |

Várias palavras são combinadas com AND e tratadas como frases literais. Iniciais de pinyin funcionam para nomes chineses: `wx` encontra 微信.

## Teclado

| Tecla | Ação |
|---|---|
| `Ctrl` duas vezes | abrir a janela mini de qualquer lugar |
| `↑` `↓` | selecionar |
| `Enter` | abrir |
| `Ctrl+Enter` | mostrar na pasta |
| `Ctrl+1` … `Ctrl+9` | abrir o resultado N |
| `Ctrl+S` | alternar ordenação (relevância / recente / antigo / maior / nome) |
| `Ctrl+F` | ir para a busca |
| `Esc` | limpar / fechar painel |

## Bandeja e ajustes

- **Bandeja**: busca detalhada · busca mini · ajustes · sobre · ajuda · comentários · sair.
- **Ajustes**: iniciar com o Windows, atalho Ctrl duplo, tema, idioma, escopo do índice, manutenção (atualizar, reconstruir nomes, autodiagnóstico), ferramentas avançadas.
- Fechar a janela apenas a esconde; o programa continua na bandeja.

## Ferramentas avançadas

Ficam em **Ajustes → Avançado** ou **Mais ajustes**; a busca diária funciona sem elas.

- **Coleções de índices (vários bancos)**: vários índices independentes, cada um com seu banco e escopo. Alterne entre eles ou busque em todos. Para buscar em uma única pasta **não** é preciso criar outro banco: digite `D:\pasta\ palavra`.
- **Buscas salvas**: salve uma consulta frequente (aceita `D:\pasta\`) com um nome e execute com um clique. Só no seu computador.
- **Por que não encontro?**: lista arquivos cujo texto não pôde ser analisado (criptografados, danificados, digitalizações enormes) com o motivo e permite **Tentar tudo novamente**.
- **Ir para a página do PDF**: quando há uma ocorrência no texto do PDF, **Ir para página** abre o PDF naquela página. Digitalizações sem camada de texto não podem ser localizadas assim.
- **Backup de ajustes**: exporta/importa tema, idioma, escopo, coleções e buscas salvas. **Não** inclui o banco de índices nem a licença; antes de importar, os arquivos anteriores são salvos.
- **Modo de compatibilidade (renderização por software)**: ative se a janela mostrar blocos pretos, tela branca ou falhas de desenho; requer reiniciar.
- **Locais de rede (NAS / compartilhamentos)**: adicione `\\NAS\share\folder` no escopo. Não são monitorados em tempo real: clique em **Atualizar** após mudanças; a disponibilidade depende da sua licença.

## OCR de documentos completos

A indexação normal faz OCR das **6 primeiras páginas** de um PDF digitalizado (20 s por documento). Se precisar buscar páginas posteriores, use **Ajustes → Avançado → Reconhecer todo o documento digitalizado**. Ele processa página por página e grava no mesmo índice; algumas centenas de páginas podem levar minutos. O OCR é local, com modelos incluídos.

## Onde ficam os dados

Tudo junto ao programa. Se essa pasta for somente leitura, o programa usa `%LOCALAPPDATA%\SecondBrain\data`.

- `brain.db` — o índice (nomes + texto)
- `scope.json` — pastas indexadas
- `settings.json` — tema, idioma, atalhos
- `apps.json` — entradas fixadas/ocultas

Para mover: feche o programa, copie a pasta inteira e execute o exe lá. Para desinstalar: use o desinstalador ou apague a pasta.

## Privacidade

- Análise, OCR e indexação ficam na sua máquina. Nomes de arquivo e texto não são enviados.
- Conexões: **Verificar atualizações**; **relatórios de erro desidentificados** (gravados localmente e enviados apenas se o desenvolvedor configurou um receptor; sem nomes ou texto; você pode pré-visualizar, exportar ou desativar o registro local); e a tradução que você acionar.
- O serviço HTTP escuta apenas `127.0.0.1` e valida `Host` / `Origin`. `/api/*` exige requisições da mesma origem.
- Apagar `brain.db` remove o índice por completo.

## Limites conhecidos

- PDFs digitalizados: 6 primeiras páginas por padrão; use o OCR completo para o resto. Letra à mão ou borrada pode falhar.
- `.doc/.xls/.ppt/.wps` antigos exigem Office ou WPS; sem eles, só busca por nome.
- Pastas não têm “conteúdo”, só nome e data.
- Locais de rede não são monitorados em tempo real.
- Somente Windows.

## Linha de comando

```bash
Memex.exe                     # abrir a janela principal
Memex.exe invoice             # abrir com uma consulta
Memex.exe --settings          # abrir ajustes
Memex.exe --mini              # abrir a janela mini
Memex.exe --silent            # segundo plano, esperar Ctrl duplo
Memex.exe --lang en invoice   # forçar interface em inglês (zh idem)
Memex.exe update              # escanear + indexar + limpar
Memex.exe index scope.json    # só índice de texto (retomável)
Memex.exe search palavra [n] [ext] [caminho]
Memex.exe prune               # remover entradas de arquivos apagados
Memex.exe serve [porta]       # só interface web, 8765 por padrão
Memex.exe selftest            # autodiagnóstico com dados sintéticos
```

Parâmetros da URL: `?q=palavra`, `?panel=settings`, `?lang=zh|en`.

---

Para compilar do código, empacotar e conhecer as decisões de design, consulte o `README.md` do repositório.
