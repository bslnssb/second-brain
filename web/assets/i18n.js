/* Memex 官网多语言：只切文字，不动视频与图片。
   字典按「中文原文」取译文，顺序固定为 en / es / hi / pt / ja。 */
(function () {
  var ORDER = ['en', 'es', 'hi', 'pt', 'ja'];

  var T = {
  "用得别扭、想要什么功能，直接说，每一条我们都会看。": ["If something feels off, or you want a feature, just say it — we read every one.", "Si algo no te cuadra o echas en falta una función, dilo: leemos todos los mensajes.", "कहीं अटके हों या कोई सुविधा चाहिए, तो बताइए — हम हर संदेश पढ़ते हैं।", "Se algo te incomodar ou quiseres uma função, diz: lemos todas as mensagens.", "使いにくい点や欲しい機能があれば、直接教えてください。すべて目を通します。"],
  "提个意见": ["Send feedback", "Enviar comentarios", "सुझाव भेजें", "Enviar opinião", "意見を送る"],
  "快搜窗": ["Quick Search", "Búsqueda rápida", "क्विक सर्च", "Busca rápida", "クイック検索"],
  "详情窗": ["Detail View", "Vista detallada", "विस्तृत दृश्य", "Visão detalhada", "詳細ビュー"],
  "与 AI": ["With AI", "Con IA", "AI के साथ", "Com IA", "AI と使う"],
  "定价": ["Pricing", "Precios", "मूल्य", "Preços", "料金"],
  "路线图": ["Roadmap", "Hoja de ruta", "रोडमैप", "Roteiro", "ロードマップ"],
  "快搜窗就这么大一块，双击 Ctrl 随时叫出来": ["Quick Search is just this big — double-tap Ctrl and it's there", "La búsqueda rápida es así de pequeña: doble Ctrl y aparece", "क्विक सर्च बस इतना ही है — Ctrl दो बार दबाएँ, तुरंत आ जाएगा", "A busca rápida é só deste tamanho: dois Ctrl e ela aparece", "クイック検索はこの小ささ。Ctrl を2回押せばいつでも呼び出せます"],
  "搜文件，也搜正文内容": ["Search files, and what is inside them", "Buscar un archivo, más rápido que abrirlo", "फ़ाइल ढूँढना, उसे खोलने से भी तेज़", "Achar um arquivo, mais rápido que abri-lo", "ファイルも中身の文章も検索"],
  "Word、Excel、PPT、PDF、Markdown、代码和扫描件等几十种格式，都不用先打开。文件名和正文一起匹配，输两个字，匹配的内容按相关度排在下面，回车直接打开。": ["Word, Excel, PPT, PDF, Markdown, code, scanned pages and dozens more formats — nothing to open first. File names and body text match together. Type two characters, results line up by relevance, press Enter to open.", "Word, Excel, PPT, PDF, Markdown, código y escaneos: no hay que abrir nada. Escribe dos letras y los archivos aparecen por relevancia; Enter para abrir.", "Word, Excel, PPT, PDF, Markdown, कोड और स्कैन — पहले कुछ खोलने की ज़रूरत नहीं। दो अक्षर लिखें, फ़ाइलें प्रासंगिकता के क्रम में नीचे आ जाती हैं, Enter दबाएँ।", "Word, Excel, PPT, PDF, Markdown, código e digitalizações: nada de abrir antes. Digite duas letras, os arquivos aparecem por relevância; Enter para abrir.", "Word、Excel、PPT、PDF、Markdown、コード、スキャンなど数十種類の形式を、開かずに検索。ファイル名と本文を一緒に照合し、2文字入力するだけで関連度順に並び、Enter で開けます。"],
  "下载 Windows 版": ["Download for Windows", "Descargar para Windows", "Windows के लिए डाउनलोड करें", "Baixar para Windows", "Windows 版をダウンロード"],
  "下载": ["Download", "Descargar", "डाउनलोड", "Baixar", "ダウンロード"],
  "本地全文索引 · 扫描件与图片也能搜": ["Local full-text index · scans and images too", "Índice local · escaneos incluidos", "लोकल फ़ुल-टेक्स्ट इंडेक्स · स्कैन और तस्वीरें भी", "Índice local · digitalizações incluídas", "ローカル全文インデックス・スキャンや画像も検索"],
  "文件名、正文、图片里的字，": ["File names, body text, words inside images,", "Nombres de archivo, texto e imágenes,", "फ़ाइल नाम, दस्तावेज़ का पाठ, तस्वीरों के अंदर लिखा शब्द,", "Nomes de arquivo, texto e imagens,", "ファイル名、本文、画像の中の文字、"],
  "一个框全搜到。": ["all found in one box.", "todo en una sola caja.", "सब एक ही बॉक्स में।", "tudo em uma única caixa.", "1つのボックスでまとめて検索。"],
  "双击 Ctrl 唤出，选中即读原文。": ["Double-tap Ctrl, read the original.", "Doble Ctrl, lee el original.", "Ctrl दो बार, मूल पढ़ें।", "Duplo Ctrl, leia o original.", "Ctrl を2回押して呼び出し、選べば原文を表示。"],
  "快、准、全程离线。": ["Fast, precise, offline.", "Rápido, preciso, offline.", "तेज़, सटीक, ऑफ़लाइन।", "Rápido, preciso, offline.", "高速、正確、完全オフライン。"],
  "看它怎么用": ["See how it works", "Ver cómo funciona", "देखें कैसे काम करता है", "Veja como funciona", "使い方を見る"],
  "免费使用 · 不用注册 · 搜索不上传": ["Free · no sign-up · nothing uploaded", "Gratis · sin registro · sin subidas", "मुफ़्त · रजिस्ट्रेशन नहीं · कुछ अपलोड नहीं", "Grátis · sem cadastro · nada enviado", "無料・登録不要・アップロードなし"],
  "简要搜索栏": ["Quick panel", "Barra rápida", "क्विक सर्च बार", "Barra rápida", "クイック検索バー"],
  "播放演示": ["Play demo", "Reproducir demo", "डेमो चलाएँ", "Reproduzir demo", "デモを再生"],
  "详情搜索栏": ["Detail window", "Vista detallada", "विस्तृत दृश्य", "Visão detalhada", "詳細検索バー"],
  "0.18 秒": ["0.18 s", "0,18 s", "0.18 सेकंड", "0,18 s", "0.18 秒"],
  "敲下第一个字，九条结果已经排好。": ["By the first keystroke, nine results are already lined up.", "Al primer carácter, nueve resultados ya están ordenados.", "पहला अक्षर दबाते ही नौ नतीजे तैयार मिलते हैं।", "Na primeira tecla, nove resultados já estão na lista.", "最初の1文字で、9件の結果がすでに並ぶ。"],
  "换个范围": ["Switch scope", "Cambiar alcance", "दायरा बदलें", "Mudar escopo", "検索範囲を切り替え"],
  "全部、文件名、正文，想从哪儿找就切哪儿。": ["All, file name or body — switch to wherever you want to look.", "Todo, nombre de archivo o texto: cambia a donde quieras buscar.", "सब, फ़ाइल नाम या पाठ — जहाँ चाहें वहाँ खोजें।", "Tudo, nome do arquivo ou texto: mude para onde quiser buscar.", "すべて・ファイル名・本文から、探したい範囲へ。"],
  "选中即读": ["Select and read", "Selecciona y lee", "चुनें और पढ़ें", "Selecione e leia", "選ぶだけ原文表示"],
  "点中哪一条，正文当场摊开，不用换窗口。": ["Click a hit and the source opens right there, no window switching.", "Pulsa un resultado y el original se abre ahí mismo, sin cambiar de ventana.", "किसी नतीजे पर क्लिक करें, मूल पाठ वहीं खुल जाता है, विंडो बदलने की ज़रूरत नहीं।", "Clique em um resultado e o original abre ali mesmo, sem trocar de janela.", "行を選ぶと本文がその場で開き、ウィンドウを切り替え不要。"],
  "名字 + 正文": ["Name + body", "Nombre + texto", "नाम + पाठ", "Nome + texto", "名前＋本文"],
  "文件名没命中的，正文里那句话照样被翻出来。": ["Even when the file name misses, that line inside the document still surfaces.", "Aunque el nombre no coincida, la frase dentro del documento aparece igual.", "नाम में न मिले तो भी दस्तावेज़ के अंदर की वह पंक्ति मिल जाती है।", "Mesmo que o nome não bata, a frase dentro do documento aparece.", "ファイル名にヒットしなくても、本文のその一文を拾い上げる。"],
  "先看一眼": ["Take a peek", "Un vistazo", "एक नज़र", "Uma olhada", "まず一目確認"],
  "不用打开任何软件，那一页就在右边。": ["No app to open — that page simply shows on the right.", "Sin abrir ningún programa: esa página aparece a la derecha.", "कोई ऐप खोले बिना वह पेज दाईं ओर दिख जाता है।", "Sem abrir nenhum programa: a página aparece à direita.", "アプリを開かなくても、そのページが右に表示。"],
  "一步落地": ["One step to the file", "Un paso y listo", "एक कदम में फ़ाइल तक", "Um passo e pronto", "ワンクリックでファイルへ"],
  "回车打开，或者直接定位到它所在的文件夹。": ["Press Enter to open, or jump straight to its folder.", "Pulsa Enter para abrir o salta directo a su carpeta.", "Enter दबाकर खोलें, या सीधे उसके फ़ोल्डर पर जाएँ।", "Pressione Enter para abrir ou vá direto à pasta dele.", "Enter で開く。またはフォルダーを直接表示。"],
  "中文": ["Chinese", "Chino", "चीनी", "Chinês", "中国語"],
  "AI 很会写，但它不知道你硬盘里有什么": ["AI writes well, but it doesn't know what is on your disk", "La IA escribe bien, pero no sabe qué hay en tu disco", "AI लिख तो अच्छा लेता है, पर आपकी डिस्क में क्या है, यह नहीं जानता", "A IA escreve bem, mas não sabe o que há no seu disco", "AI は書くのは得意でも、ディスクの中身は知らない"],
  "4 段原文": ["4 excerpts", "4 fragmentos", "4 अंश", "4 trechos", "原文 4 件"],
  "押金协议、对账进度表、差异说明、付款条款，一次递全": ["Deposit agreement, reconciliation sheet, variance note, payment terms — all handed over at once", "Acuerdo de depósito, hoja de conciliación, nota de diferencias y condiciones de pago: todo de una vez", "डिपॉज़िट समझौता, मिलान शीट, अंतर नोट, भुगतान शर्तें — सब एक साथ", "Acordo de depósito, planilha de conciliação, nota de divergências e condições de pagamento — tudo de uma vez", "敷金契約、照合表、差異メモ、支払条件を一度に渡す"],
  "3 个数字": ["3 figures", "3 cifras", "3 आँकड़े", "3 números", "数字 3 つ"],
  "12%、3 个工作日、66,300 元，每个都能点回源文件": ["12%, 3 business days, ¥66,300 — each figure traces back to its source file", "12 %, 3 días hábiles, 66.300 ¥: cada cifra vuelve a su archivo de origen", "12%, 3 कार्यदिवस, 66,300 युआन — हर आँकड़ा अपनी मूल फ़ाइल तक जाता है", "12%, 3 dias úteis, ¥66.300 — cada número volta ao arquivo de origem", "12%、3営業日、66,300元。すべて元ファイルまでたどれる"],
  "0 上传": ["0 uploads", "0 subidas", "0 अपलोड", "0 envios", "アップロード 0 件"],
  "取哪几段、发给谁，全程由你决定": ["Which excerpts to pull and where to send them is always your call", "Qué fragmentos tomar y a quién enviarlos siempre lo decides tú", "कौन-से अंश लें और किसे भेजें, यह हमेशा आपका फ़ैसला है", "Quais trechos pegar e para quem enviar é sempre você quem decide", "どの抜粋を渡すか、誰に渡すかは、すべて自分で決められる"],
  "让它凭空写，你拿到的是通用模板；把原文和出处一起递过去，它写的才是你这件事。Memex 不替你调模型、也不上传一个字，它只负责把该给的那几行找出来。": ["Ask it to invent and you get a generic template; hand over the source text with citations and it writes about your actual case. Memex never calls a model for you and never uploads a word — it only finds the lines worth handing over.", "Pídele que invente y recibirás una plantilla genérica; dale el texto original con sus fuentes y escribirá sobre tu caso real. Memex no llama a ningún modelo por ti ni sube una sola palabra: solo encuentra las líneas que merece la pena entregar.", "इसे खाली लिखने कहेंगे तो सामान्य टेम्पलेट मिलेगा; मूल पाठ और स्रोत साथ देंगे तो यह आपके असली मामले पर लिखेगा। Memex आपके लिए कोई मॉडल नहीं चलाता और एक शब्द भी अपलोड नहीं करता — यह बस वे पंक्तियाँ ढूँढता है जो देनी चाहिए।", "Peça para inventar e você recebe um modelo genérico; entregue o texto original com as fontes e ele escreve sobre o seu caso real. O Memex não chama nenhum modelo por você nem envia uma palavra: só encontra as linhas que vale entregar.", "適当に書かせれば汎用テンプレートしか出ない。原文と出典を一緒に渡せば、書かれるのは自分の案件に即した内容。Memex はモデルを呼ばず、1文字もアップロードしない。渡すべき数行を見つけるだけ。"],
  "直接问": ["Just ask", "Pregunta directo", "सीधे पूछें", "Pergunte direto", "そのまま質問"],
  "帮我把「杭远」这个项目的押金条款整理成一段汇报。": ["Please turn the deposit clauses of the Hangyuan project into a short report.", "Resume en un párrafo las cláusulas de depósito del proyecto Hangyuan.", "हैंगयुआन प्रोजेक्ट के डिपॉज़िट क्लॉज़ को एक पैराग्राफ में संक्षेप कर दें।", "Resuma em um parágrafo as cláusulas de depósito do projeto Hangyuan.", "「杭遠」プロジェクトの敷金条項を短い報告にまとめて。"],
  "模型": ["Model", "Modelo", "मॉडल", "Modelo", "モデル"],
  "我这边没有你项目的合同和台账，只能给你一个通用模板。如果你把相关条款贴过来，我可以按你的表述整理。": ["I don't have your project's contracts or ledgers, so all I can give is a generic template. Paste the clauses in and I can organize them in your words.", "No tengo los contratos ni los libros de tu proyecto, así que solo puedo darte una plantilla genérica. Si pegas las cláusulas, puedo ordenarlas con tus palabras.", "मेरे पास आपके प्रोजेक्ट के अनुबंध या बहीखाते नहीं हैं, इसलिए सिर्फ़ सामान्य टेम्पलेट दे सकता हूँ। संबंधित क्लॉज़ चिपका दें तो आपके शब्दों में व्यवस्थित कर दूँगा।", "Não tenho os contratos nem os livros do seu projeto, então só posso dar um modelo genérico. Cole as cláusulas e eu organizo nas suas palavras.", "そちらにある契約書と台帳を持っていないので、汎用テンプレートしか出せません。該当条項を貼ってもらえれば、そちらの表現でまとめます。"],
  "合同": ["Contract", "Contrato", "अनुबंध", "Contrato", "契約書"],
  "台账": ["Ledger", "Libro", "बहीखाता", "Livro", "台帳"],
  "条款原文": ["Clause text", "Texto de la cláusula", "क्लॉज़ का पाठ", "Texto da cláusula", "条項原文"],
  "它一个都读不到": ["It can read none of them", "No puede leer ninguno", "इनमें से एक भी नहीं पढ़ सकता", "Não consegue ler nenhum deles", "1つも読めない"],
  "你手上明明有：签过的合同、在跑的对账表、上一版说明。它们都在硬盘里，不在这个对话框里。": ["You do have them: signed contracts, a live reconciliation sheet, the previous brief. They sit on your disk, not in this chat box.", "Los tienes: contratos firmados, la hoja de conciliación en curso, la versión anterior del informe. Están en tu disco, no en este cuadro de chat.", "आपके पास हैं: साइन किए अनुबंध, चालू मिलान शीट, पिछला विवरण। वे आपकी डिस्क पर हैं, इस चैट बॉक्स में नहीं।", "Você os tem: contratos assinados, a planilha de conciliação em uso, a versão anterior do relatório. Eles estão no seu disco, não nesta caixa de chat.", "手元にはあるはず：締結済みの契約書、運用中の照合表、前版のメモ。それらはディスクにあって、このチャットボックスにはない。"],
  "没有上下文 · 只能给模板": ["No context · template only", "Sin contexto · solo plantilla", "संदर्भ नहीं · सिर्फ़ टेम्पलेट", "Sem contexto · só modelo", "文脈なし・テンプレートのみ"],
  "先从 Memex 取上下文": ["Pull context from Memex first", "Primero toma contexto de Memex", "पहले Memex से संदर्भ लें", "Primeiro pegue contexto do Memex", "まず Memex から文脈を取り出す"],
  "已收到 4 段原文": ["4 source excerpts received", "4 fragmentos recibidos", "4 मूल अंश मिले", "4 trechos recebidos", "原文 4 件を受領"],
  "本地命中 4 段": ["4 local hits", "4 coincidencias locales", "4 लोकल हिट", "4 resultados locais", "ローカルで 4 件ヒット"],
  "杭远": ["Hangyuan", "Hangyuan", "हैंगयुआन", "Hangyuan", "杭遠"],
  "押金协议-2026.pdf": ["Deposit-Agreement-2026.pdf", "Acuerdo-Deposito-2026.pdf", "डिपॉज़िट-समझौता-2026.pdf", "Acordo-Deposito-2026.pdf", "敷金契約-2026.pdf"],
  "第 3 节": ["Section 3", "Sección 3", "धारा 3", "Seção 3", "第3条"],
  "对账进度表-2026-11.xlsx": ["Reconciliation-Schedule-2026-11.xlsx", "Conciliacion-Avance-2026-11.xlsx", "मिलान-प्रगति-2026-11.xlsx", "Conciliacao-Avancos-2026-11.xlsx", "照合表-2026-11.xlsx"],
  "差异明细": ["Variance detail", "Detalle de diferencias", "अंतर का विवरण", "Detalhe das diferenças", "差異明細"],
  "对账差异说明-2026Q4.docx": ["Variance-Notes-2026Q4.docx", "Nota-Diferencias-2026Q4.docx", "अंतर-टिप्पणी-2026Q4.docx", "Nota-Diferencas-2026Q4.docx", "照合差異メモ-2026Q4.docx"],
  "本期结论": ["This period's conclusion", "Conclusión del período", "इस अवधि का निष्कर्ष", "Conclusão do período", "当期の結論"],
  "付款条款-2026-11.md": ["Payment-Terms-2026-11.md", "Terminos-Pago-2026-11.md", "भुगतान-शर्तें-2026-11.md", "Termos-Pagamento-2026-11.md", "支払条件-2026-11.md"],
  "押金返还": ["Deposit return", "Devolución del depósito", "डिपॉज़िट वापसी", "Devolução do depósito", "敷金返還"],
  "拿这 4 段写出来的一段": ["Written from those 4 excerpts", "Escrito con esos 4 fragmentos", "इन 4 अंशों से लिखा गया", "Escrito com esses 4 trechos", "この4件から書いた一文"],
  "金额、天数、条号都对得上上面 4 个文件": ["Amounts, days and clause numbers all match the 4 files above", "Importes, días y números de cláusula coinciden con los 4 archivos de arriba", "रकम, दिन और धारा संख्या ऊपर की चारों फ़ाइलों से मेल खाती हैं", "Valores, dias e números de cláusula batem com os 4 arquivos acima", "金額、日数、条号が上の4ファイルすべてと一致"],
  "有原文 · 能落到具体条款和金额": ["Has the source · lands on exact clauses and amounts", "Con el original · llega a cláusulas e importes exactos", "मूल पाठ के साथ · सटीक धारा और रकम तक", "Com o original · chega a cláusulas e valores exatos", "原文あり・具体的な条項と金額まで落とせる"],
  "详情面板里「复制路径」「读一段正文看看」都在手边：搜到哪一句，就把那一句连出处一起带走。全程不上传，发不发由你决定。": ["In the detail panel, Copy path and Read the body are right there: whatever line you find, take it away with its source. Nothing is uploaded; you decide what leaves your machine.", "En el panel de detalle tienes Copiar ruta y Leer el texto a mano: la frase que encuentres se va con su fuente. Nada se sube; tú decides qué sale de tu equipo.", "विवरण पैनल में «पथ कॉपी करें» और «पाठ पढ़ें» हाथ में हैं: जो पंक्ति मिले, उसे स्रोत के साथ ले जाएँ। कुछ भी अपलोड नहीं होता; क्या भेजना है, यह आप तय करते हैं।", "No painel de detalhes, Copiar caminho e Ler o texto estão à mão: a linha que você achar vai embora com a fonte. Nada é enviado; você decide o que sai da sua máquina.", "詳細パネルには「パスをコピー」「本文を読む」がすぐ手元に。見つけた一文を、出典ごと持ち出せます。アップロードは一切なし。送るかどうかは自分で決められます。"],
  "不只是快": ["More than fast", "Más que rápido", "सिर्फ़ तेज़ नहीं", "Mais que rápido", "速さだけじゃない"],
  "搜得准只是开头，剩下的是顺手。": ["Finding it is only the start; everything after should feel effortless.", "Encontrarlo es solo el principio; lo demás debe salir solo.", "ढूँढना तो बस शुरुआत है; बाकी सब आसान होना चाहिए।", "Encontrar é só o começo; o resto precisa fluir.", "正確に探せるのは最初の一歩。あとは手軽さ。"],
  "装完就能搜": ["Searchable right after install", "Busca lista al instalar", "इंस्टॉल के बाद तुरंत खोजें", "Busca pronta após instalar", "インストール後すぐ検索"],
  "桌面、下载、文档默认就在范围里，不用先挑一遍目录。": ["Desktop, Downloads and Documents are in scope by default — no folder picking first.", "Escritorio, Descargas y Documentos ya están incluidos: no hay que elegir carpetas antes.", "डेस्कटॉप, डाउनलोड और डॉक्यूमेंट डिफ़ॉल्ट में हैं — पहले फ़ोल्डर चुनने की ज़रूरत नहीं।", "Área de trabalho, Downloads e Documentos já entram por padrão — sem escolher pastas antes.", "デスクトップ、ダウンロード、ドキュメントが最初から対象。フォルダーを選ぶ手間なし。"],
  "按你的习惯改": ["Adjust it to your habits", "Ajústalo a tu forma de trabajar", "अपनी आदत के मुताबिक बदलें", "Ajuste ao seu jeito", "自分の使い方に合わせる"],
  "唤出键、索引范围、排除项，都能在设置里改，改完立即生效。": ["Hotkey, index scope and exclusions are all editable in Settings, effective immediately.", "Atajo, alcance del índice y exclusiones se editan en Ajustes y se aplican al instante.", "हॉटकी, इंडेक्स दायरा और बहिष्करण सेटिंग्स में बदलें, तुरंत लागू होते हैं।", "Atalho, escopo do índice e exclusões são editáveis nas Configurações e valem na hora.", "呼び出しキー、インデックス範囲、除外項目は設定で変更でき、即時反映。"],
  "只在需要时出现": ["Shows up only when needed", "Aparece solo cuando hace falta", "सिर्फ़ ज़रूरत पर दिखता है", "Aparece só quando precisa", "必要なときだけ現れる"],
  "常驻却不占桌面，唤出是一条细带子，Esc 就收起。": ["Always running yet out of the way: it appears as a slim strip, and Esc puts it away.", "Siempre activo pero sin estorbar: aparece como una franja fina y Esc lo recoge.", "हमेशा चालू, पर डेस्कटॉप पर जगह नहीं लेता: एक पतली पट्टी खुलती है, Esc से बंद।", "Sempre ativo sem atrapalhar: aparece como uma faixa fina e o Esc recolhe.", "常駐してもデスクトップを邪魔しない。呼び出すと細い帯で表示され、Esc で閉じる。"],
  "Word、Excel、PPT、PDF，正文都能搜": ["Word, Excel, PPT, PDF — the text is all searchable", "Word, Excel, PPT, PDF: todo el texto es buscable", "Word, Excel, PPT, PDF — सारा पाठ खोजा जा सकता है", "Word, Excel, PPT, PDF — todo o texto é buscável", "Word、Excel、PPT、PDF も本文検索可能"],
  "不用先打开文件。表格里的数、幻灯片上的字、扫描件、代码注释，建好索引随时可搜。": ["No need to open the file first. Numbers in sheets, words on slides, scans and code comments are searchable once indexed.", "Sin abrir el archivo antes. Números de hojas, texto de diapositivas, escaneos y comentarios de código se buscan una vez indexados.", "पहले फ़ाइल खोलने की ज़रूरत नहीं। शीट के आँकड़े, स्लाइड के शब्द, स्कैन और कोड टिप्पणियाँ इंडेक्स होते ही खोजी जा सकती हैं।", "Sem abrir o arquivo antes. Números de planilhas, texto de slides, digitalizações e comentários de código ficam buscáveis após indexados.", "ファイルを開く必要はない。表の数字、スライドの文字、スキャン、コードのコメントまで、インデックス作成後いつでも検索。"],
  "换个前缀，就是另一个搜索框": ["Change the prefix, get another search box", "Cambia el prefijo y tienes otro buscador", "प्रीफ़िक्स बदलें, दूसरा सर्च बॉक्स", "Troque o prefixo e vira outra caixa de busca", "接頭辞を変えれば、別の検索ボックスに"],
  "双击 Ctrl，它就在这儿": ["Double-tap Ctrl and it's right there", "Dos toques en Ctrl y ya está ahí", "Ctrl पर दो बार टैप करें, और यह वहीं है", "Dois toques no Ctrl e ele está ali", "Ctrl を2回押すと、すぐそこ"],
  "不用找图标，也不用切窗口。双击 Ctrl 唤出快搜，双击 Alt 直接开详情窗，Esc 收起。": ["No hunting for an icon, no switching windows. Double-tap Ctrl for quick search, double-tap Alt for the detail view, Esc to dismiss.", "Sin buscar íconos ni cambiar de ventana. Doble toque en Ctrl abre la búsqueda rápida, doble toque en Alt la vista de detalle, Esc para cerrar.", "आइकन ढूँढने या विंडो बदलने की ज़रूरत नहीं। Ctrl पर दो बार टैप करें तो तेज़ खोज, Alt पर दो बार टैप करें तो विवरण दृश्य, बंद करने के लिए Esc।", "Sem procurar ícone nem trocar de janela. Dois toques no Ctrl para a busca rápida, dois no Alt para a visão de detalhe, Esc para fechar.", "アイコンを探す必要も、ウィンドウを切り替える必要もない。Ctrl を2回でクイック検索、Alt を2回で詳細ビュー、Esc で閉じる。"],
  "搜索源自己加、前缀自己定——你通往一切的捷径。": ["Add your own sources, set your own prefixes — your shortcut to everything.", "Añade tus propias fuentes, elige tus prefijos: tu atajo a todo.", "अपने स्रोत जोड़ें, प्रीफ़िक्स खुद तय करें — सब कुछ पाने का आपका शॉर्टकट।", "Adicione suas fontes, defina seus prefixos — seu atalho para tudo.", "検索ソースは自分で追加、接頭辞も自分で決定——すべてへの近道。"],
  "打两个字，全出来": ["Two letters, everything shows up", "Dos letras y aparece todo", "दो अक्षर, सब सामने", "Duas letras, tudo aparece", "2文字で、すべて表示"],
  "找教程，直接列视频": ["Find tutorials, videos listed right there", "Encuentra tutoriales, los vídeos aparecen ahí", "ट्यूटोरियल खोजें, वीडियो वहीं सूचीबद्ध", "Ache tutoriais, vídeos listados ali mesmo", "チュートリアルを探せば、動画を直接一覧"],
  "打 yt 再按空格，视频直接列出来。": ["Type yt then space — videos list right there.", "Escribe yt y espacio: los vídeos aparecen ahí.", "yt लिखकर स्पेस दबाएँ — वीडियो वहीं सूचीबद्ध।", "Digite yt e espaço: os vídeos aparecem ali.", "yt と入力してスペースを押すと、動画がそのまま並ぶ。"],
  "同样能打：": ["Same for these:", "Lo mismo con:", "इनके लिए भी:", "O mesmo com:", "これも同じように："],
  "稿子、数据、图表、查重报告按改动时间排在一起。": ["Drafts, data, charts and similarity reports, ordered by when they changed.", "Borradores, datos, gráficos e informes de similitud, ordenados por fecha de cambio.", "ड्राफ़्ट, डेटा, चार्ट और समानता रिपोर्ट, बदलाव के समय के क्रम में।", "Rascunhos, dados, gráficos e relatórios de similaridade, ordenados pela data de alteração.", "原稿、データ、図表、類似チェック報告を更新日時順に並べる。"],
  "搜不到，就开浏览器": ["Nothing local? Open the browser", "¿No aparece? Abre el navegador", "न मिले? ब्राउज़र खोलें", "Não achou? Abra o navegador", "見つからなければ、ブラウザーを開く"],
  "打 g 加空格切到 Google，回车浏览器里出结果。": ["Type g then space to switch to Google; Enter opens the results in your browser.", "Escribe g y espacio para pasar a Google; Enter abre los resultados en el navegador.", "g लिखकर स्पेस दबाएँ, Google चालू; Enter से नतीजे ब्राउज़र में खुलते हैं।", "Digite g e espaço para ir ao Google; Enter abre os resultados no navegador.", "g と入力してスペースで Google に切り替え、Enter でブラウザーに結果を表示。"],
  "查个术语，不用开浏览器": ["Look up a term, no browser needed", "Consulta un término sin abrir el navegador", "शब्द देखें, ब्राउज़र खोलने की ज़रूरत नहीं", "Consulte um termo sem abrir o navegador", "用語を調べるのに、ブラウザー不要"],
  "打 wiki 再按空格，词条直接列出来。": ["Type wiki then space and the entries list right there.", "Escribe wiki y espacio y las entradas aparecen ahí mismo.", "wiki लिखकर स्पेस दबाएँ, प्रविष्टियाँ वहीं सूचीबद्ध हो जाती हैं।", "Digite wiki e espaço e os verbetes aparecem ali mesmo.", "wiki と入力してスペースを押すと、項目がそのまま並ぶ。"],
  "除了搜文件，还有六件顺手的事": ["Besides files, six things within reach", "Además de archivos, seis cosas a mano", "फ़ाइलों के अलावा, छह और काम हाथ में", "Além de arquivos, seis coisas à mão", "ファイル検索のほかに、便利な機能が6つ"],
  "都在这个快搜窗里：右上角三颗键管着五件，Ctrl+G 管第六件。用不上就不管，用起来少开五个软件。": ["All in this one panel: three keys at the top right cover five jobs, Ctrl+G covers the sixth. Ignore them if you don't need them; use them and you skip five other apps.", "Todo en este panel: tres botones arriba a la derecha cubren cinco tareas y Ctrl+G la sexta. Ignóralos si no los necesitas; úsalos y te ahorras cinco programas.", "सब इसी पैनल में: ऊपर दाएँ तीन बटन पाँच काम संभालते हैं, छठा काम Ctrl+G। ज़रूरत न हो तो छोड़ दें; इस्तेमाल करें तो पाँच ऐप बच जाते हैं।", "Tudo neste painel: três botões no canto superior direito cobrem cinco tarefas, Ctrl+G cobre a sexta. Ignore se não precisar; usando, você dispensa cinco programas.", "すべてこのクイック検索バーの中。右上の3つのキーが5機能を担当し、Ctrl+G が6つ目を担当。使わなければそのままで、使えばアプリを5つ開かずに済む。"],
  "跳进另存为": ["Jump into Save As", "Saltar a Guardar como", "सेव ऐज़ में सीधे जाएँ", "Pular para Salvar como", "「名前を付けて保存」へジャンプ"],
  "Ctrl+G，目录直接落进对话框": ["Ctrl+G drops the folder right into the dialog", "Ctrl+G lleva la carpeta al diálogo", "Ctrl+G सीधे डायलॉग में फ़ोल्डर डालता है", "Ctrl+G leva a pasta direto ao diálogo", "Ctrl+G でフォルダーがダイアログに直接入る"],
  "看看怎么用": ["See how to use it", "Ver cómo se usa", "देखें कैसे इस्तेमाल करें", "Veja como usar", "使い方を見る"],
  "屏幕截图": ["Screen capture", "Captura de pantalla", "स्क्रीन कैप्चर", "Captura de tela", "画面キャプチャ"],
  "框一块屏，直接粘进聊天框": ["Frame an area, paste it straight into the chat", "Enmarca una zona y pégala en el chat", "क्षेत्र चुनें, सीधे चैट में पेस्ट करें", "Selecione uma área e cole direto no chat", "範囲を囲んで、チャットにそのまま貼り付け"],
  "截图识字": ["Capture and OCR", "Captura y OCR", "कैप्चर और OCR", "Captura e OCR", "キャプチャ OCR"],
  "框一块屏幕，字当场认出来": ["Frame the screen and the text is read on the spot", "Enmarca la pantalla y el texto se reconoce al instante", "स्क्रीन का हिस्सा चुनें, पाठ वहीं पहचाना जाता है", "Selecione a tela e o texto é reconhecido na hora", "画面を囲むと、その場で文字を認識"],
  "截图翻译": ["Capture and translate", "Captura y traduce", "कैप्चर और अनुवाद", "Captura e traduza", "キャプチャ翻訳"],
  "框到外文，译文并排出来": ["Frame foreign text and the translation appears side by side", "Enmarca texto extranjero y la traducción sale al lado", "विदेशी पाठ चुनें, अनुवाद साथ-साथ दिखता है", "Selecione texto estrangeiro e a tradução aparece ao lado", "外国語を囲むと、訳文が並んで表示"],
  "剪贴板历史": ["Clipboard history", "Historial del portapapeles", "क्लिपबोर्ड इतिहास", "Histórico da área de transferência", "クリップボード履歴"],
  "复制过的东西回头就能找": ["Anything you copied stays findable", "Todo lo que copiaste sigue localizable", "कॉपी की हुई चीज़ बाद में मिल जाती है", "Tudo o que você copiou continua encontrável", "一度コピーしたものは、後からでも見つかる"],
  "聚合翻译": ["Aggregated translation", "Traducción agregada", "एग्रीगेटेड अनुवाद", "Tradução agregada", "統合翻訳"],
  "一段话，几家引擎一起翻": ["One paragraph, several engines at once", "Un párrafo, varios motores a la vez", "एक पैराग्राफ़, कई इंजन एक साथ", "Um parágrafo, vários motores ao mesmo tempo", "1つの文を、複数のエンジンで同時に翻訳"],
  "装之前，你可能想问的几件事": ["What you may want to ask before installing", "Lo que quizá quieras preguntar antes de instalar", "इंस्टॉल से पहले जो पूछना चाहें", "O que você pode querer perguntar antes de instalar", "インストール前に気になりそうなこと"],
  "都在这里说清楚，省得装完才发现哪儿不对。": ["Answered here, so nothing surprises you afterwards.", "Todo aclarado aquí, para que nada te sorprenda después.", "यहाँ सब साफ़, ताकि बाद में कुछ चौंकाए नहीं।", "Tudo esclarecido aqui, para nada te surpreender depois.", "ここで全部説明。インストール後に気づく手間を省きます。"],
  "文件会不会被传到网上？": ["Are my files uploaded?", "¿Se suben mis archivos?", "क्या मेरी फ़ाइलें अपलोड होती हैं?", "Meus arquivos são enviados?", "ファイルはネットにアップロードされますか？"],
  "不会。": ["No.", "No.", "नहीं।", "Não.", "されません。"],
  "Windows 上的本地全文检索。文件名与正文一起搜，扫描件也能搜。双击 Ctrl 唤快搜窗，双击 Alt 直接开详情窗。": ["Local full-text search on Windows. File names and body text searched together, scans included. Double-tap Ctrl for Quick Search, double-tap Alt for Detail View.", "Búsqueda local de texto completo en Windows. Nombres y texto a la vez, escaneos incluidos. Doble Ctrl para la barra rápida, doble Alt para la vista detallada.", "Windows पर लोकल फ़ुल-टेक्स्ट खोज। फ़ाइल नाम और पाठ साथ, स्कैन भी। Ctrl दो बार — क्विक सर्च, Alt दो बार — विस्तृत दृश्य।", "Busca local de texto completo no Windows. Nomes e texto juntos, digitalizações incluídas. Duplo Ctrl para a busca rápida, duplo Alt para a visão detalhada.", "Windows 向けのローカル全文検索。ファイル名と本文を一緒に検索し、スキャンも対象。Ctrl を2回でクイック検索、Alt を2回で詳細ビュー。"],
  "源码仓库": ["Source repo", "Repositorio", "सोर्स रेपो", "Repositório", "ソースリポジトリ"],
  "发布页": ["Releases", "Versiones", "रिलीज़", "Versões", "リリース"],
  "反馈与问题": ["Feedback & issues", "Comentarios y problemas", "फ़ीडबैक और समस्याएँ", "Feedback e problemas", "フィードバック・問題報告"],
  "社区讨论": ["Community", "Comunidad", "कम्युनिटी", "Comunidade", "コミュニティ"],
  "顺手五件": ["Five handy tools", "Cinco utilidades", "पाँच काम की चीज़ें", "Cinco utilitários", "便利ツール5選"],
  "定价与商用授权": ["Pricing & commercial license", "Precios y licencia comercial", "मूल्य और व्यावसायिक लाइसेंस", "Preços e licença comercial", "料金・商用ライセンス"],
  "性能基准": ["Benchmarks", "Rendimiento", "बेंचमार्क", "Benchmarks", "ベンチマーク"],
  "公开路线图": ["Public roadmap", "Hoja de ruta pública", "सार्वजनिक रोडमैप", "Roteiro público", "公開ロードマップ"],
  "下载与安装": ["Download & install", "Descarga e instalación", "डाउनलोड और इंस्टॉल", "Download e instalação", "ダウンロード・インストール"],
  "更新日志": ["Changelog", "Novedades", "चेंजलॉग", "Changelog", "更新履歴"],
  "使用手册": ["Manual", "Manual", "मैनुअल", "Manual", "マニュアル"],
  "个人免费 · 商用授权": ["Free for personal use · commercial license", "Gratis para uso personal · licencia comercial", "व्यक्तिगत उपयोग मुफ़्त · व्यावसायिक लाइसेंस", "Grátis para uso pessoal · licença comercial", "個人利用無料・商用ライセンスあり"],
  "让一切触手可及": ["Everything, within reach.", "Todo, al alcance de la mano.", "सब कुछ, आपकी पहुँच में।", "Tudo ao seu alcance.", "すべてを手の届くところへ。"],
  "保持更新": ["Stay in the loop", "Mantente al día", "अपडेट रहें", "Fique por dentro", "最新情報を受け取る"],
  "新版本、功能变化和路线图都发在 GitHub，没有垃圾邮件。": ["New builds, feature changes and roadmap updates all land on GitHub. No spam.", "Las versiones nuevas, los cambios y la hoja de ruta salen en GitHub. Sin spam.", "नए बिल्ड, फ़ीचर बदलाव और रोडमैप सब GitHub पर। कोई स्पैम नहीं।", "Novas versões, mudanças e roteiro saem no GitHub. Sem spam.", "新バージョン、機能変更、ロードマップはすべて GitHub で公開。スパムなし。"],
  "顺手六件": ["Six handy tools", "Seis utilidades", "छह काम की चीज़ें", "Seis utilitários", "便利ツール6選"],
  "快捷键": ["Shortcuts", "Atajos", "शॉर्टकट", "Atalhos", "ショートカット"],
  "常见问题": ["FAQ", "Preguntas frecuentes", "सामान्य प्रश्न", "Perguntas frequentes", "よくある質問"],
  "点击任意处关闭 · ESC": ["Click anywhere to close · ESC", "Clic en cualquier sitio para cerrar · ESC", "कहीं भी क्लिक करके बंद करें · ESC", "Clique em qualquer lugar para fechar · ESC", "どこかをクリックで閉じる・ESC"],
  "能搜哪些格式？": ["Which formats are searchable?", "¿Qué formatos se pueden buscar?", "कौन-से फ़ॉर्मैट खोजे जा सकते हैं?", "Quais formatos são buscáveis?", "検索できる形式は？"],
  "只记得半句、还记错一个字呢？": ["Only half a sentence, and a typo on top?", "¿Solo recuerdas media frase y encima con una errata?", "आधा वाक्य याद है, ऊपर से एक अक्षर ग़लत?", "Só lembra meia frase e ainda com um erro?", "半句しか覚えておらず、1文字間違えていたら？"],
  "网盘、局域网、移动硬盘里的算不算？": ["What about cloud drives, LAN and external disks?", "¿Y las nubes, la red local y los discos externos?", "क्लाउड ड्राइव, LAN और बाहरी डिस्क?", "E nuvem, rede local e HD externo?", "クラウドストレージ、LAN、外付けディスクは？"],
  "哪些搜不到？": ["What won't it find?", "¿Qué no encuentra?", "क्या नहीं मिलेगा?", "O que ele não encontra?", "検索できないものは？"],
  "要背快捷键吗？": ["Do I need to memorize shortcuts?", "¿Hay que memorizar atajos?", "शॉर्टकट याद करने पड़ेंगे?", "Preciso decorar atalhos?", "ショートカットを覚える必要は？"],
  "播放简要搜索栏演示": ["Play the Quick Search demo", "Reproducir la demo de la barra rápida", "क्विक सर्च डेमो चलाएँ", "Reproduzir a demo da busca rápida", "クイック検索バーのデモを再生"],
  "播放详情搜索栏演示": ["Play the Detail View demo", "Reproducir la demo de la vista detallada", "विस्तृत दृश्य डेमो चलाएँ", "Reproduzir a demo da visão detalhada", "詳細検索バーのデモを再生"],
  "播放查百科条目的演示": ["Play the encyclopedia lookup demo", "Reproducir la demo de consulta de enciclopedia", "विश्वकोश खोज का डेमो चलाएँ", "Reproduzir a demo de consulta à enciclopédia", "百科事典項目検索のデモを再生"],
  "播放": ["Play", "Reproducir", "चलाएँ", "Reproduzir", "再生"],
  "上一张": ["Previous", "Anterior", "पिछली", "Anterior", "前へ"],
  "下一张": ["Next", "Siguiente", "अगली", "Próxima", "次へ"],
  "关闭": ["Close", "Cerrar", "बंद करें", "Fechar", "閉じる"],
  "Memex 简要搜索栏：双击 Ctrl 唤出，输入「杭远」，文件名的命中排在上面，正文的命中排在下面，每行挂一个 Ctrl+N": ["Memex Quick Search (English UI): type harbourline, file-name hits on top and body-text hits below, each row with its own Ctrl+N", "Memex barra rápida: doble Ctrl, escribe Hangyuan, los aciertos de nombre arriba y los de texto abajo, cada fila con su Ctrl+N", "Memex क्विक सर्च: Ctrl दो बार, «Hangyuan» लिखें, फ़ाइल नाम के नतीजे ऊपर और पाठ के नीचे, हर पंक्ति पर Ctrl+N", "Memex busca rápida: duplo Ctrl, digite Hangyuan, resultados de nome em cima e de texto embaixo, cada linha com seu Ctrl+N", "Memex クイック検索バー：Ctrl を2回で呼び出し、「杭遠」と入力するとファイル名のヒットが上、本文のヒットが下に並び、各行に Ctrl+N"],
  "Memex 详情搜索栏：搜「杭远 押金」，押金协议 PDF 排第一，右侧是它的原页": ["Memex Detail View (English UI): searching harbourline deposit puts the deposit agreement PDF first, with its original page on the right", "Memex vista detallada: al buscar Hangyuan depósito, el PDF del acuerdo queda primero y su página original a la derecha", "Memex विस्तृत दृश्य: «Hangyuan deposit» खोजने पर डिपॉज़िट समझौता PDF पहले, दाईं ओर उसका मूल पेज", "Memex visão detalhada: buscar Hangyuan depósito coloca o PDF do acordo em primeiro, com a página original à direita", "Memex 詳細検索バー：「杭遠 敷金」で検索すると敷金契約 PDF が1番目、右側にその原文ページ"],
  "Memex 快搜窗搜「论文」，四条结果：论文数据-异常值处理.md、论文数据-清洗脚本.py、论文终稿-归档版.docx、论文终稿-答辩版.docx": ["Memex Quick Search for 论文 (paper): four results — the outlier-cleaning notes, the cleaning script, the archived final draft and the defense draft", "Memex barra rápida buscando 论文 (tesis): cuatro resultados: notas de valores atípicos, script de limpieza, versión final archivada y versión para la defensa", "Memex क्विक सर्च में «论文» (पेपर): चार नतीजे — आउटलायर नोट्स, क्लीनिंग स्क्रिप्ट, आर्काइव अंतिम ड्राफ़्ट और डिफ़ेंस ड्राफ़्ट", "Memex busca rápida por 论文 (artigo): quatro resultados — notas de outliers, script de limpeza, versão final arquivada e versão para a defesa", "Memex クイック検索バーで「論文」を検索、4件の結果：論文データ-外れ値処理.md、論文データ-クリーニングスクリプト.py、論文最終稿-アーカイブ版.docx、論文最終稿-発表版.docx"],
  "回车后 Google 在浏览器里打开「扩散模型 综述」的搜索结果": ["After Enter, Google opens the results for 扩散模型 综述 (diffusion model survey) in the browser", "Tras pulsar Enter, Google abre en el navegador los resultados de 扩散模型 综述 (estudio de modelos de difusión)", "Enter के बाद Google ब्राउज़र में «扩散模型 综述» (डिफ़्यूज़न मॉडल सर्वे) के नतीजे खोलता है", "Após Enter, o Google abre no navegador os resultados de 扩散模型 综述 (survey de modelos de difusão)", "Enter 後にブラウザーで Google の「拡散モデル 総説」検索結果が開く"],
  "Memex 快搜窗打 wiki 按空格切到词条模式，搜「机器学习」，四条条目：机器学习、深度学习、支持向量机、神经网络": ["Memex Quick Search: type wiki and space to switch to entries, search 机器学习 (machine learning) and get four entries: machine learning, deep learning, SVM, neural networks", "Memex barra rápida: escribe wiki y espacio para pasar a entradas, busca 机器学习 (aprendizaje automático) y obtiene cuatro: aprendizaje automático, profundo, SVM, redes neuronales", "Memex क्विक सर्च: wiki और स्पेस से प्रविष्टि मोड, «机器学习» (मशीन लर्निंग) खोजें — चार प्रविष्टियाँ: मशीन लर्निंग, डीप लर्निंग, SVM, न्यूरल नेटवर्क", "Memex busca rápida: digite wiki e espaço para entrar em verbetes, busque 机器学习 (aprendizado de máquina) e veja quatro: aprendizado de máquina, profundo, SVM, redes neurais", "Memex クイック検索バーで wiki と入力してスペース、項目モードに切り替え、「機械学習」で4件：機械学習、深層学習、サポートベクターマシン、ニューラルネットワーク"],
  "屏幕截图：在合同上框一段，松手就进了剪贴板，切到微信按 Ctrl+V 直接发出去": ["Screen capture: frame a paragraph on the contract, release and it lands in the clipboard — switch to WeChat and Ctrl+V sends it", "Captura: enmarca un párrafo del contrato, suelta y va al portapapeles; cambia a WeChat y con Ctrl+V se envía", "स्क्रीन कैप्चर: अनुबंध पर एक पैराग्राफ़ चुनें, छोड़ते ही क्लिपबोर्ड में — WeChat में जाकर Ctrl+V से भेजें", "Captura de tela: selecione um parágrafo do contrato, solte e ele vai para a área de transferência — no WeChat, Ctrl+V envia", "画面キャプチャ：契約書の一部を囲むと、離した時点でクリップボードへ。WeChat に切り替えて Ctrl+V ですぐ送信"],
  "截图识字：在通知上框住一段，快搜窗里立刻列出同样的两行文字，可一键复制": ["Capture and OCR: frame a paragraph on the notice and the same two lines appear in Quick Search, ready to copy", "Captura y OCR: enmarca un párrafo de la notificación y las mismas dos líneas aparecen en la barra rápida, listas para copiar", "कैप्चर और OCR: सूचना पर एक पैराग्राफ़ चुनें, वही दो पंक्तियाँ क्विक सर्च में आ जाती हैं, कॉपी के लिए तैयार", "Captura e OCR: selecione um parágrafo do aviso e as mesmas duas linhas aparecem na busca rápida, prontas para copiar", "キャプチャ OCR：通知の一部を囲むと、同じ2行のテキストがクイック検索バーにすぐ表示され、ワンクリックでコピー"],
  "截图翻译：在英文合同上框住一段，右边按段给出中文译文": ["Capture and translate: frame a paragraph on the English contract and the Chinese translation appears beside it", "Captura y traduce: enmarca un párrafo del contrato en inglés y la traducción al chino aparece al lado", "कैप्चर और अनुवाद: अंग्रेज़ी अनुबंध पर एक पैराग्राफ़ चुनें, बगल में चीनी अनुवाद दिखता है", "Captura e traduza: selecione um parágrafo do contrato em inglês e a tradução em chinês aparece ao lado", "キャプチャ翻訳：英語の契約書の一部を囲むと、右側に段落ごとの日本語訳が表示"],
  "剪贴板历史：图片、文字、复制走的文件按时间排在一处，顶部有五个筛选": ["Clipboard history: images, text and copied files in one timeline, with five filters on top", "Historial del portapapeles: imágenes, texto y archivos copiados en una línea de tiempo, con cinco filtros arriba", "क्लिपबोर्ड इतिहास: तस्वीरें, पाठ और कॉपी की गई फ़ाइलें एक समय-रेखा में, ऊपर पाँच फ़िल्टर", "Histórico da área de transferência: imagens, texto e arquivos copiados numa linha do tempo, com cinco filtros no topo", "クリップボード履歴：画像、テキスト、コピーしたファイルが時系列で1か所に。上部に5つのフィルター"],
  "聚合翻译：把一句英文打进搜索框，两家引擎同时给出中文，各自带一个一键复制": ["Aggregated translation: type an English sentence and two engines return Chinese at once, each with one-click copy", "Traducción agregada: escribe una frase en inglés y dos motores devuelven chino a la vez, cada uno con copia en un clic", "एग्रीगेटेड अनुवाद: अंग्रेज़ी वाक्य लिखें, दो इंजन एक साथ चीनी देते हैं, हर एक पर एक-क्लिक कॉपी", "Tradução agregada: digite uma frase em inglês e dois motores devolvem chinês de uma vez, cada um com cópia em um clique", "統合翻訳：英語の文を検索ボックスに入力すると、2つのエンジンが同時に日本語を表示し、それぞれワンクリックコピー付き"],
  "@aiout": ["A deposit of <mark>12%</mark> of the contract value goes into an escrow account agreed by both parties and arrives within 10 business days of signing; once the reconciliation matches and acceptance passes, the escrow agent releases it within <mark>3 business days</mark>. This period's variance is <mark>CNY 66,300</mark>, of which 48,600 is a timing difference from a payment crossing into the next month, with two items awaiting Hangyuan finance.", "El depósito del <mark>12%</mark> del importe del contrato se ingresa en una cuenta de custodia acordada por ambas partes y llega en 10 días hábiles desde la firma; cuando la conciliación cuadra y se aprueba la recepción, el custodio lo libera en <mark>3 días hábiles</mark>. La diferencia del período es de <mark>66.300 CNY</mark>, de la cual 48.600 corresponde a un desfase por un pago que cruza de mes, y quedan dos puntos pendientes del área financiera de Hangyuan.", "अनुबंध राशि का <mark>12%</mark> डिपॉज़िट दोनों पक्षों के एस्क्रो खाते में जाता है और हस्ताक्षर के 10 कार्यदिवस में पहुँचता है; मिलान और स्वीकृति के बाद एस्क्रो एजेंट <mark>3 कार्यदिवस</mark> में जारी करता है। इस अवधि का अंतर <mark>66,300 युआन</mark> है, जिसमें 48,600 भुगतान तिथि अगले महीने में जाने के कारण है, और दो बिंदु हैंगयुआन वित्त से पुष्टि के लिए बाकी हैं।", "O depósito de <mark>12%</mark> do valor do contrato vai para uma conta de custódia acordada entre as partes e chega em 10 dias úteis após a assinatura; quando a conciliação fecha e a aceitação é aprovada, o custodiante libera em <mark>3 dias úteis</mark>. A diferença do período é de <mark>CNY 66.300</mark>, dos quais 48.600 são diferença de data por um pagamento que virou o mês, e dois pontos aguardam o financeiro da Hangyuan.", "契約金額の<mark>12%</mark>に相当する敷金は、双方合意のエスクロー口座に支払われ、調印から10営業日以内に入金される。照合が一致し検収に合格した後、エスクロー代理人は<mark>3営業日</mark>以内に返還する。当期の差異は<mark>66,300元</mark>で、うち48,600元は支払が翌月にまたぐタイミング差異、2件は杭遠財務の確認待ち。"],
  "@fa_offline": ["No. <b>Indexing, search and OCR all run on this machine</b>, so it works offline too. The app has no upload path and no account.", "No. <b>La indexación, la búsqueda y el OCR se ejecutan en tu equipo</b>, así que también funciona sin conexión. El programa no tiene canal de subida ni cuentas.", "नहीं। <b>इंडेक्सिंग, खोज और OCR सब इसी मशीन पर चलते हैं</b>, इसलिए ऑफ़लाइन भी काम करता है। ऐप में अपलोड का कोई रास्ता नहीं और कोई अकाउंट नहीं।", "Não. <b>A indexação, a busca e o OCR rodam nesta máquina</b>, então funciona offline também. O programa não tem canal de envio nem conta.", "いいえ。<b>インデックス作成、検索、OCR はすべてこのマシン上で動作</b>するため、オフラインでも使えます。アプリにアップロード経路もアカウントもありません。"],
  "@fa_formats": ["pdf, docx, xlsx, pptx, epub, rtf, html, md, txt and most code files; <b>scans and screenshots go through the built-in OCR</b>, with nothing extra to install.", "pdf, docx, xlsx, pptx, epub, rtf, html, md, txt y la mayoría de archivos de código; <b>los escaneos y las capturas pasan por el OCR integrado</b>, sin instalar nada más.", "pdf, docx, xlsx, pptx, epub, rtf, html, md, txt और ज़्यादातर कोड फ़ाइलें; <b>स्कैन और स्क्रीनशॉट अंदर के OCR से गुज़रते हैं</b>, कुछ और इंस्टॉल नहीं करना।", "pdf, docx, xlsx, pptx, epub, rtf, html, md, txt e a maioria dos arquivos de código; <b>digitalizações e capturas passam pelo OCR integrado</b>, sem instalar mais nada.", "pdf、docx、xlsx、pptx、epub、rtf、html、md、txt とほとんどのコードファイル。<b>スキャンやスクリーンショットは内蔵 OCR</b> で処理でき、追加インストールは不要です。"],
  "@fa_fuzzy": ["Multiple words, any order, fuzzy matching — Chinese names even work by pinyin initials. The matching line comes <b>with its surrounding text</b>, so no opening the file and scrolling.", "Varias palabras, cualquier orden, coincidencia difusa; los nombres en chino funcionan incluso por iniciales pinyin. La frase aparece <b>con su contexto</b>, sin abrir el archivo y buscar.", "कई शब्द, कोई भी क्रम, फ़ज़ी मिलान — चीनी नाम पिनयिन के पहले अक्षरों से भी। मिली पंक्ति <b>आसपास के पाठ के साथ</b> दिखती है, फ़ाइल खोलकर ढूँढना नहीं।", "Várias palavras, qualquer ordem, correspondência aproximada; nomes em chinês funcionam até por iniciais pinyin. A linha aparece <b>com o texto ao redor</b>, sem abrir o arquivo e rolar.", "複数語は順不同、あいまい一致にも対応。中国語の名前はピンインの頭文字でも検索可能。一致した行は<b>前後の文脈ごと</b>表示されるので、ファイルを開いてスクロールする必要はありません。"],
  "@fa_cloud": ["If it's indexed, it counts. Only <b>the copy visible on this machine</b> is indexed, so files not yet synced from the cloud won't show up.", "Si está indexado, cuenta. Solo se indexa <b>la copia visible en este equipo</b>, así que lo que aún no bajó de la nube no aparece.", "इंडेक्स में है तो गिना जाएगा। सिर्फ़ <b>इस मशीन पर दिखने वाली कॉपी</b> इंडेक्स होती है, इसलिए क्लाउड से सिंक न हुई फ़ाइलें नहीं दिखेंगी।", "Se está indexado, conta. Só <b>a cópia visível nesta máquina</b> é indexada, então arquivos ainda não sincronizados da nuvem não aparecem.", "インデックス済みなら対象です。ただし<b>このマシンに見えているコピー</b>だけがインデックスされるため、クラウドから未同期のファイルは表示されません。"],
  "@fa_miss": ["Files inside encrypted archives, drives not added to the index, cloud files not downloaded yet. They aren't on this machine, so they won't appear — <b>we won't pretend otherwise</b>.", "Lo que está dentro de archivos cifrados, unidades fuera del índice y archivos en la nube sin descargar. No están en este equipo, así que no aparecen: <b>no fingimos haberlos encontrado</b>.", "एन्क्रिप्टेड आर्काइव के अंदर की फ़ाइलें, इंडेक्स में न जुड़ी ड्राइव, अभी डाउनलोड न हुई क्लाउड फ़ाइलें। ये इस मशीन पर नहीं हैं, इसलिए नहीं दिखेंगी — <b>हम झूठ नहीं बोलेंगे</b>।", "Arquivos dentro de compactados criptografados, unidades fora do índice e arquivos na nuvem ainda não baixados. Não estão nesta máquina, então não aparecem — <b>não vamos fingir que encontramos</b>.", "暗号化アーカイブ内のファイル、インデックスに追加していないドライブ、未ダウンロードのクラウドファイル。このマシンにないものは表示されません——<b>そうでないふりはしません</b>。"],
  "@fa_keys": ["No. Double-tap <b>Ctrl</b> to summon, type a few letters, <b>Enter</b> opens it, <b>Ctrl+Enter</b> jumps straight to its folder; to see the original page, double-tap <b>Alt</b>.", "No. Doble pulsación de <b>Ctrl</b> para abrirlo, escribe unas letras, <b>Enter</b> lo abre, <b>Ctrl+Enter</b> salta directo a su carpeta; para ver la página original, doble pulsación de <b>Alt</b>.", "नहीं। <b>Ctrl</b> दो बार दबाकर खोलें, कुछ अक्षर लिखें, <b>Enter</b> से खुलेगा, <b>Ctrl+Enter</b> सीधे उसके फ़ोल्डर पर ले जाएगा; मूल पेज देखना हो तो <b>Alt</b> दो बार दबाएँ।", "Não. Duplo toque em <b>Ctrl</b> para abrir, digite algumas letras, <b>Enter</b> abre, <b>Ctrl+Enter</b> vai direto à pasta; para ver a página original, duplo toque em <b>Alt</b>.", "いいえ。<b>Ctrl</b> を2回で呼び出し、数文字入力して <b>Enter</b> で開く、<b>Ctrl+Enter</b> でフォルダーへ直接移動。原文ページを見るには <b>Alt</b> を2回。"],
  "你的 AI，从此不再瞎猜": ["Your AI no longer has to guess", "Tu IA deja de adivinar", "अब आपका AI अंदाज़ा नहीं लगाएगा", "Sua IA não precisa mais adivinhar", "あなたの AI は、もう推測に頼らない"],
  "本地文件成为它的上下文，写出来的每一句，都能落回你的文件。": ["Local files become its context, and every sentence it writes can be traced back to your files.", "Tus archivos locales se convierten en su contexto y cada frase que escribe se remonta a tus archivos.", "आपकी लोकल फ़ाइलें ही उसका संदर्भ बनती हैं, और लिखा हुआ हर वाक्य आपकी फ़ाइलों तक टिकता है।", "Seus arquivos locais viram o contexto dela, e cada frase escrita volta aos seus arquivos.", "ローカルファイルがコンテキストになり、書かれた一文一文があなたのファイルにたどれます。"],
  "了解更多": ["Learn more", "Más información", "और जानें", "Saiba mais", "詳しく見る"],
  "帮我把杭远这个项目的押金条款整理成一段汇报。": ["Turn the deposit clauses for the Hangyuan project into a short report.", "Resume en un párrafo las cláusulas de depósito del proyecto Hangyuan.", "हैंगयुआन प्रोजेक्ट की डिपॉज़िट क्लॉज़ को एक रिपोर्ट में बदल दो।", "Resuma em um parágrafo as cláusulas de depósito do projeto Hangyuan.", "「杭遠」プロジェクトの敷金条項を短い報告にまとめて。"],
  "正在用 Memex 检索本地文件…": ["Searching local files with Memex…", "Buscando en archivos locales con Memex…", "Memex से लोकल फ़ाइलें खोजी जा रही हैं…", "Pesquisando arquivos locais com o Memex…", "Memex でローカルファイルを検索中…"],
  "已在本地检索": ["Searched locally", "Buscado en local", "लोकल में खोजा गया", "Pesquisado localmente", "ローカルで検索済み"],
  "命中 4 段 · 来自 4 个文件": ["4 excerpts matched · from 4 files", "4 fragmentos encontrados · de 4 archivos", "4 अंश मिले · 4 फ़ाइलों से", "4 trechos encontrados · de 4 arquivos", "4 件ヒット・4 ファイルから"],
  "第 3 节 ›": ["Section 3 ›", "Sección 3 ›", "धारा 3 ›", "Seção 3 ›", "第3条 ›"],
  "差异明细 ›": ["Variance detail ›", "Detalle de diferencias ›", "अंतर विवरण ›", "Detalhe da diferença ›", "差異明細 ›"],
  "本期结论 ›": ["This period's conclusion ›", "Conclusión del período ›", "इस अवधि का निष्कर्ष ›", "Conclusão do período ›", "当期の結論 ›"],
  "押金返还 ›": ["Deposit return ›", "Devolución del depósito ›", "डिपॉज़िट वापसी ›", "Devolução do depósito ›", "敷金返還 ›"],
  "押金条款的汇报整理好了，依据下面 4 份本地文档。": ["The report on the deposit clauses is ready, based on the 4 local documents below.", "El informe de las cláusulas de depósito está listo, según los 4 documentos locales de abajo.", "डिपॉज़िट क्लॉज़ की रिपोर्ट तैयार है, नीचे दी गई 4 लोकल फ़ाइलों के आधार पर।", "O relatório das cláusulas de depósito está pronto, com base nos 4 documentos locais abaixo.", "敷金条項の報告をまとめました。根拠は以下のローカル文書4件です。"],
  "杭远-押金条款汇报.docx": ["Hangyuan-Deposit-Clauses-Report.docx", "Hangyuan-Informe-Clausulas-Deposito.docx", "Hangyuan-Deposit-Clauses-Report.docx", "Hangyuan-Relatorio-Clausulas-Deposito.docx", "杭遠-敷金条項報告.docx"],
  "点击打开": ["Click to open", "Haz clic para abrir", "खोलने के लिए क्लिक करें", "Clique para abrir", "クリックで開く"],
  "让 AI 拥有它真正需要的内容": ["Give AI what it actually needs", "Dale a la IA lo que de verdad necesita", "AI को वही दें जो उसे सच में चाहिए", "Dê à IA o que ela realmente precisa", "AI に本当に必要な情報を"],
  "AI 知道互联网上的一切，而 Memex 让它更懂你的硬盘。检索在本地静默完成，只把最相关的那几段递过去，不复制、不上传。": ["AI knows everything on the internet; Memex helps it understand your disk. Search runs quietly on your machine, handing over only the most relevant excerpts — no copying, no uploading.", "La IA lo sabe todo de internet; Memex le ayuda a entender tu disco. La búsqueda ocurre en silencio en tu máquina y solo entrega los fragmentos más relevantes: sin copiar ni subir nada.", "AI इंटरनेट की सब कुछ जानता है; Memex उसे आपकी डिस्क समझाता है। खोज आपकी मशीन पर चुपचाप होती है और सिर्फ़ सबसे प्रासंगिक अंश आगे जाते हैं — कोई कॉपी नहीं, कोई अपलोड नहीं।", "A IA sabe tudo da internet; o Memex a ajuda a entender o seu disco. A busca acontece em silêncio na sua máquina e entrega só os trechos mais relevantes — sem copiar, sem enviar.", "AI はインターネットのすべてを知っている。Memex はそれをあなたのディスクにも詳しくする。検索はローカルで静かに行われ、最も関連する数段落だけを渡す。コピーもアップロードもない。"],
  "豆包": ["Doubao", "Doubao", "Doubao", "Doubao", "Doubao"],
  "开放使用，适配 AI 工具": ["Open and ready for AI tools", "Abierto y listo para herramientas de IA", "खुला और AI टूल्स के लिए तैयार", "Aberto e pronto para ferramentas de IA", "オープンに使え、AI ツールに対応"],
  "通过 MCP 接入，豆包、DeepSeek、Claude、Cursor、Cherry Studio、Trae 都能直接读你的本地文件。": ["Connect via MCP, and Doubao, DeepSeek, Claude, Cursor, Cherry Studio and Trae can read your local files directly.", "Conéctalo por MCP y Doubao, DeepSeek, Claude, Cursor, Cherry Studio y Trae podrán leer tus archivos locales directamente.", "MCP से जोड़ें, और Doubao, DeepSeek, Claude, Cursor, Cherry Studio व Trae सीधे आपकी लोकल फ़ाइलें पढ़ सकते हैं।", "Conecte via MCP e Doubao, DeepSeek, Claude, Cursor, Cherry Studio e Trae leem seus arquivos locais diretamente.", "MCP で接続すれば、Doubao、DeepSeek、Claude、Cursor、Cherry Studio、Trae がローカルファイルを直接読めます。"],
  "把这些文件的要点整理成一份汇报。": ["Summarize the key points of these files into a report.", "Resume los puntos clave de estos archivos en un informe.", "इन फ़ाइलों के मुख्य बिंदुओं को एक रिपोर्ट में संक्षेप करो।", "Resuma os pontos principais desses arquivos em um relatório.", "これらのファイルの要点を報告にまとめて。"],
  "正在检索本地文件…": ["Searching local files…", "Buscando archivos locales…", "लोकल फ़ाइलें खोजी जा रही हैं…", "Pesquisando arquivos locais…", "ローカルファイルを検索中…"],
  "发送前确认": ["Confirm before sending", "Confirma antes de enviar", "भेजने से पहले पुष्टि करें", "Confirme antes de enviar", "送信前に確認"],
  "即将分享给 AI 的内容": ["Content about to be shared with AI", "Contenido que se compartirá con la IA", "AI के साथ साझा किया जाने वाला कंटेंट", "Conteúdo que será compartilhado com a IA", "AI に共有しようとしている内容"],
  "杭远-押金协议-2026.pdf": ["Hangyuan-Deposit-Agreement-2026.pdf", "Hangyuan-Acuerdo-Deposito-2026.pdf", "Hangyuan-Deposit-Agreement-2026.pdf", "Hangyuan-Acordo-Deposito-2026.pdf", "杭遠-敷金契約-2026.pdf"],
  "…押金按合同金额 12% 存入双方认可的托管账户，签署后 10 个工作日内到账…": ["…the deposit, 12% of the contract value, goes into an escrow account agreed by both parties and arrives within 10 business days of signing…", "…el depósito, equivalente al 12% del contrato, entra en una cuenta de custodia acordada por ambas partes y llega en 10 días hábiles desde la firma…", "…अनुबंध राशि का 12% डिपॉज़िट दोनों पक्षों की सहमति वाले एस्क्रो खाते में जमा होगा और हस्ताक्षर के 10 कार्यदिवसों में पहुँचेगा…", "…o depósito, 12% do valor do contrato, vai para uma conta de custódia acordada pelas duas partes e chega em até 10 dias úteis após a assinatura…", "…敷金は契約金額の12%を双方合意のエスクロー口座に入金し、調印から10営業日以内に着金…"],
  "不允许": ["Deny", "Denegar", "अस्वीकार करें", "Negar", "許可しない"],
  "允许": ["Allow", "Permitir", "अनुमति दें", "Permitir", "許可する"],
  "从底层构建的隐私保护": ["Privacy by design", "Privacidad desde el diseño", "नींव से निजता की रक्षा", "Privacidade desde a base", "土台から組み込まれたプライバシー"],
  "索引和搜索只在本地跑。哪几段发给 AI、发不发，都得你点一下。": ["Indexing and search run only on your machine. Which excerpts go to AI — and whether any go at all — waits for your click.", "La indexación y la búsqueda solo se ejecutan en tu máquina. Qué fragmentos van a la IA y si se envían depende de tu clic.", "इंडेक्सिंग और खोज सिर्फ़ आपकी मशीन पर चलती है। AI को कौन-से अंश जाएँगे और जाएँगे या नहीं, यह आपके क्लिक पर है।", "A indexação e a busca rodam só na sua máquina. Quais trechos vão para a IA — e se vão — dependem do seu clique.", "インデックス作成と検索はローカルだけで動作。どの抜粋を AI に渡すか、渡すかどうかは、すべてあなたのクリック次第。"],
  "手机上可左右滑动看图": ["Swipe left and right to view images on mobile", "Desliza a izquierda y derecha para ver las imágenes en móvil", "मोबाइल पर चित्र देखने के लिए बाएँ-दाएँ स्वाइप करें", "Deslize para os lados no celular para ver as imagens", "スマホでは左右にスワイプして画像を表示"],
  "收起": ["Collapse", "Cerrar", "समेटें", "Recolher", "閉じる"],
  "百度": ["Baidu", "Baidu", "Baidu", "Baidu", "Baidu"],
  "抖音": ["Douyin", "Douyin", "Douyin", "Douyin", "Douyin"],
  "小红书": ["Xiaohongshu", "Xiaohongshu", "Xiaohongshu", "Xiaohongshu", "Xiaohongshu"],
  "B 站": ["Bilibili", "Bilibili", "Bilibili", "Bilibili", "Bilibili"],
  "自定义": ["Custom", "Personalizado", "कस्टम", "Personalizado", "カスタム"],
  };

  window.MX_T = T;
  window.MX_ORDER = ORDER;

  /* ---------------- 运行时 ---------------- */
  var ATTRS = ['placeholder', 'title', 'aria-label', 'alt'];
  var NATIVE = { zh: '中文（简体）', en: 'English', es: 'Español', hi: 'हिन्दी', pt: 'Português (Brasil)', ja: '日本語' };
  var SHORT = { zh: '中', en: 'EN', es: 'ES', hi: 'हि', pt: 'PT', ja: 'JA' };
  var HTML_LANG = { zh: 'zh-CN', en: 'en', es: 'es', hi: 'hi', pt: 'pt-BR', ja: 'ja' };

  var norm = function (s) { return String(s == null ? '' : s).replace(/\s+/g, ' ').trim(); };
  var snaps = null;
  var cur = 'zh';

  /* 兜底：页面内联脚本没提供 MXSRC 时，直接按稳定选择器换首屏两窗的素材 */
  var MEDIA = [
    { vid: '#quickVid', img: '#quickPane .paneImg',
      z: 'assets/zh/quick.mp4', e: 'assets/en/quick.mp4', zi: 'assets/zh/quick.png', ei: 'assets/en/quick.png' },
    { vid: '#detailVid', img: '#detailPane .paneImg',
      z: 'assets/zh/detail.mp4', e: 'assets/en/detail.mp4', zi: 'assets/zh/detail.png', ei: 'assets/en/detail.png' }
  ];
  function swapMedia(isEn) {
    MEDIA.forEach(function (m) {
      var v = document.querySelector(m.vid), i = document.querySelector(m.img);
      if (v) {
        var curv = v.getAttribute('src') || '';
        var target = isEn ? m.e : m.z;
        if (curv.split('?')[0] !== target) { try { v.pause(); } catch (e) {} v.setAttribute('src', target); try { v.load(); } catch (e) {} }
      }
      if (i) {
        var curi = (i.getAttribute('src') || '').split('?')[0];
        var ti = isEn ? m.ei : m.zi;
        if (curi !== ti) i.setAttribute('src', ti);
      }
    });
    if (isEn) { [].forEach.call(document.querySelectorAll('#quickPane,#detailPane'), function (p) { p.classList.remove('playing'); }); }
  }
  window.MXSWAP = swapMedia;

  function walk(n, out) {
    if (n.nodeType === 3) {
      var t = norm(n.nodeValue);
      if (t && T[t]) out.push({ node: n, type: 'text', key: t, orig: n.nodeValue });
      return;
    }
    if (n.nodeType !== 1) return;
    if (n.tagName === 'SCRIPT' || n.tagName === 'STYLE') return;
    if (n.getAttribute && n.getAttribute('translate') === 'no') return;
    var hk = n.getAttribute && n.getAttribute('data-i18n-html');
    if (hk) {
      out.push({ el: n, type: 'html', key: '@' + hk, orig: n.innerHTML });
      return;
    }
    for (var i = 0; i < ATTRS.length; i++) {
      var a = ATTRS[i], v = n.getAttribute && n.getAttribute(a);
      if (v && T[norm(v)]) out.push({ el: n, type: 'attr', attr: a, key: norm(v), orig: v });
    }
    for (var k = 0; k < n.childNodes.length; k++) walk(n.childNodes[k], out);
  }

  function collect() {
    if (snaps) return snaps;
    snaps = [];
    walk(document.body, snaps);
    return snaps;
  }

  function pick(key, lang) {
    if (lang === 'zh') return null;
    var row = T[key];
    if (!row) return null;
    var v = row[ORDER.indexOf(lang)];
    return v || null;
  }

  function apply(lang, persist) {
    if (['zh', 'en', 'es', 'hi', 'pt', 'ja'].indexOf(lang) < 0) lang = 'zh';
    cur = lang;
    collect().forEach(function (s) {
      var v = pick(s.key, lang) || s.orig;
      if (s.type === 'text') {
        var lead = (s.orig.match(/^\s*/) || [''])[0];
        var tail = (s.orig.match(/\s*$/) || [''])[0];
        s.node.nodeValue = lead + v + tail;
      } else if (s.type === 'html') {
        s.el.innerHTML = v;
      } else {
        s.el.setAttribute(s.attr, v);
      }
    });
    document.documentElement.lang = HTML_LANG[lang] || 'zh-CN';
    if (persist !== false) { try { localStorage.setItem('mx_lang', lang); } catch (e) {} }
    var lab = document.querySelector('[data-lang-label]');
    if (lab) lab.textContent = NATIVE[lang];
    var sh = document.querySelector('[data-lang-short]');
    if (sh) sh.textContent = SHORT[lang];
    /* 演示素材：只有英文有对应版本，其他语言沿用中文素材 */
    if (window.MXSRC) { try { window.MXSRC(lang === 'en' ? 'en' : 'zh'); } catch (e) {} }
    else { try { swapMedia(lang === 'en'); } catch (e) {} }
    [].forEach.call(document.querySelectorAll('[data-lang]'), function (b) {
      b.classList.toggle('on', b.getAttribute('data-lang') === lang);
    });
    var pick2 = document.getElementById('langPick');
    if (pick2) pick2.classList.remove('open');
    var btn = document.querySelector('.lp-btn');
    if (btn) btn.setAttribute('aria-expanded', 'false');
  }

  window.MX = { apply: apply, get lang() { return cur; }, dict: T };

  /* 顶栏语言下拉 */
  function initPicker() {
    var box = document.getElementById('langPick');
    if (!box) return;
    var btn = box.querySelector('.lp-btn');
    btn.addEventListener('click', function (e) {
      e.stopPropagation();
      var open = box.classList.toggle('open');
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
    });
    box.addEventListener('click', function (e) {
      var b = e.target.closest('[data-lang]');
      if (!b) return;
      e.stopPropagation();
      apply(b.getAttribute('data-lang'));
    });
    document.addEventListener('click', function () {
      box.classList.remove('open');
      btn.setAttribute('aria-expanded', 'false');
    });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape') { box.classList.remove('open'); btn.setAttribute('aria-expanded', 'false'); }
    });
  }

  function detectLang() {
    var list = (navigator.languages && navigator.languages.length) ? navigator.languages : [navigator.language || 'zh'];
    for (var i = 0; i < list.length; i++) {
      var code = String(list[i] || '').toLowerCase().split('-')[0];
      if (code === 'zh') return 'zh';
      if (code === 'en' || code === 'es' || code === 'hi' || code === 'pt') return code;
      if (code === 'ja') return 'ja';
    }
    return 'zh';
  }

  function boot() {
    initPicker();
    var saved = null;
    try { saved = localStorage.getItem('mx_lang'); } catch (e) {}
    if (!saved) { var d = detectLang(); if (d !== 'zh') { apply(d, false); return; } }
    if (saved && saved !== 'zh') apply(saved);
    else {
      var lab = document.querySelector('[data-lang-label]');
      if (lab) lab.textContent = NATIVE.zh;
      var sh = document.querySelector('[data-lang-short]');
      if (sh) sh.textContent = SHORT.zh;
      [].forEach.call(document.querySelectorAll('[data-lang]'), function (b) {
        b.classList.toggle('on', b.getAttribute('data-lang') === 'zh');
      });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
  else boot();
})();
