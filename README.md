# Conversor de Arquivos

Abra `dist\ConversorArquivos\ConversorArquivos.exe`, arraste um arquivo para a janela ou clique em **Escolher arquivo**. Selecione o formato e clique em **Converter**. Por padrão, o programa cria o novo arquivo na mesma pasta do original. Use **Alterar…** para escolher outro local ou nome.

No Explorador, clique com o botão direito em um arquivo e escolha **Converter arquivo…**. No Windows 11, a opção pode ficar em **Mostrar mais opções**. Para extensões compatíveis, o aplicativo também fica disponível na lista de **Abrir com**. A opção **Menu do Windows** na janela do conversor permite adicionar ou remover a integração da sua conta. Se mover o aplicativo, mantenha a pasta `_interno` junto do `.exe` e ative a integração no novo local.

## Formatos

| Origem | Saídas disponíveis |
| --- | --- |
| Imagens, incluindo PNG, JPEG, WebP, AVIF, GIF, BMP, TIFF e ICO | PNG, JPEG, WebP, AVIF, GIF, BMP, TIFF, ICO e PDF |
| PDF | PNG ou JPEG de uma página à escolha, ZIP com todas as páginas em PNG, TXT ou DOCX a partir do texto selecionável |
| TXT, Markdown, HTML, DOCX e LOG | TXT, HTML, DOCX e PDF. A conversão de documentos extrai texto. Markdown para HTML renderiza títulos, listas, tabelas e código. |
| CSV, TSV, JSON tabular, XLSX e XLSM | CSV, TSV, JSON e XLSX. O programa lê a primeira aba da planilha. Para JSON, use um array de objetos. |
| MP4, WebM, MKV, MOV, AVI e outros vídeos reconhecidos | MP4, WebM, MKV, MOV, AVI e os seis formatos de áudio da próxima linha |
| MP3, WAV, M4A, FLAC, Ogg, Opus e outros áudios reconhecidos | MP3, WAV, M4A, FLAC, Ogg Vorbis e Opus |
| ZIP, TAR, TGZ e TAR.GZ | Recompactação em ZIP ou TAR.GZ |
| Qualquer outro arquivo | Compactação em ZIP ou TAR.GZ |

Os formatos disponíveis aparecem de acordo com o tipo do arquivo. As conversões rodam localmente. A saída é salva depois que a conversão termina.

## Executar pelo código

Em um PowerShell com Python 3.14, na pasta deste projeto, rode `.\build.cmd` para instalar as dependências em `.venv` e gerar o executável. Para abrir o código direto, rode `.\.venv\Scripts\python.exe app.py`. Você também pode passar o caminho de um arquivo como argumento entre aspas.
