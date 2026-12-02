# Contexto de domínio — Sistema de Cadeia Dominial (Umbelino)

## 1. Objetivo do sistema

O sistema Cadeia Dominial, também chamado de Umbelino, tem como objetivo auxiliar na reconstrução do histórico documental e registral de imóveis, especialmente daqueles relacionados a
Terras Indígenas (TIs).

Uma cadeia dominial é constituída por documentos e atos registrais que permitem acompanhar a origem, as transmissões, as alterações e os desmembramentos de determinado imóvel ao longo do tempo.

O objetivo da inteligência artificial não é simplesmente transcrever documentos, mas identificar e estruturar as informações necessárias para reconstruir essas relações.

A IA possui caráter assistivo, e não decisório. A validação final das informações cabe ao usuário responsável pela análise.

## 2. Tipos de documento

O sistema trabalha principalmente com dois tipos de documentos:

- Matrícula;
- Transcrição.

É fundamental distinguir o tipo de documento do tipo de lançamento existente dentro dele.

### 2.1. Matrícula

A matrícula é o documento individualizado do imóvel no sistema registral instituído pela Lei nº 6.015/1973.

Normalmente, contém:

- Número da matrícula;
- Cartório de Registro de Imóveis;
- Livro;
- Data de abertura;
- Descrição do imóvel;
- Área;
- Titularidade inicial;
- Referências aos documentos antecedentes;
- Registros;
- Averbações.

Uma matrícula pode conter diversos atos registrais, realizados em momentos diferentes.

Exemplo:

    Matrícula 237
    ├── Início de matrícula
    ├── R-1
    ├── AV-2
    ├── AV-3
    ├── R-4
    ├── R-5
    ├── AV-6
    └── AV-7

Cada ato possui informações e significado próprios.

A matrícula não deve ser interpretada como um texto homogêneo contendo um único conjunto de informações.

O mesmo documento pode apresentar diferentes áreas, pessoas, datas, valores e referências registrais, cada qual associada a um ato específico.

### 2.2. Transcrição

A transcrição pertence ao sistema registral anterior à implantação do sistema de matrículas.

Documentos antigos podem apresentar estruturas muito diferentes das matrículas modernas.

É comum encontrar:

- Número da transcrição;
- Livro;
- Folha;
- Data;
- Cartório;
- Descrição do imóvel;
- Área;
- Transmitentes;
- Adquirentes;
- Natureza do título;
- Referências a registros anteriores;
- Averbações posteriores.

As transcrições podem apresentar:

- Textos manuscritos;
- Textos datilografados;
- Abreviações antigas;
- Formatação tabular;
- Anotações marginais;
- Terminologia registral histórica;
- Ausência de marcadores padronizados.

Não se deve exigir que uma transcrição apresente a mesma estrutura formal de uma matrícula moderna.

Uma matrícula pode ter origem em uma transcrição, assim como uma transcrição pode referenciar outra transcrição anterior.

## 3. Tipos de lançamento

No modelo de dados do Umbelino, existem três tipos principais de lançamento:

| Tipo | Significado |
|---|---|
| Início de matrícula | Representação do ato inicial ou conteúdo constitutivo do documento |
| Registro | Ato registral que formaliza direitos, transmissões ou outros fatos sujeitos a registro |
| Averbação | Ato que anota alterações, ocorrências ou informações relacionadas ao imóvel ou aos registros existentes |

Esses são os tipos existentes no sistema.

Não devem ser criados novos tipos de lançamento ou campos no formulário sem uma decisão explícita do projeto.

### 3.1. Início de matrícula

Identificador interno:

    inicio_matricula

Representa o conteúdo inicial do documento registral.

Embora seja denominado "início de matrícula" no sistema, também é utilizado para representar o conteúdo inicial de documentos antigos, como transcrições.

É uma classificação operacional do Umbelino, e não uma afirmação de que uma transcrição antiga seja juridicamente
uma matrícula.

Normalmente, esse lançamento contém:

- Data de abertura ou data do ato inicial;
- Descrição do imóvel;
- Área declarada;
- Titularidade inicial;
- Referências ao documento de origem;
- Cartório;
- Livro e folha, quando aplicáveis;
- Observações pertinentes.

O início de matrícula possui especial importância para a reconstrução da cadeia dominial porque frequentemente identifica o documento antecedente.

Exemplo:

    Matrícula 6.141

    Origem:
    R. 5, da matrícula 237, livro nº 2,
    fls. 237, de 06/05/2002, deste Cartório.

Nesse caso, a matrícula 6.141 está relacionada à matrícula
237, especificamente ao registro R-5.

A referência precisa ser interpretada como uma unidade
semântica, preservando a associação entre número, tipo
de documento, livro, folha, cartório e ato referenciado.

#### Cuidados na identificação

O início de matrícula não é necessariamente o primeiro
parágrafo do PDF.

Antes dele podem existir:

- Cabeçalhos;
- Certidões;
- Identificação do cartório;
- Selos;
- Informações administrativas;
- Declarações de autenticidade.

O início deve ser identificado pelo conteúdo registral,
e não simplesmente pela posição do texto na página.

### 3.2. Registro

Identificador interno:

    registro

Os registros são frequentemente identificados por marcadores
como:

    R-1
    R.1
    R. 1-237
    R: 1
    R-5-237

Um registro pode representar:

- Compra e venda;
- Doação;
- Permuta;
- Inventário e partilha;
- Adjudicação;
- Arrematação;
- Constituição de hipoteca;
- Constituição de outros direitos reais;
- Outros atos sujeitos a registro.

Nem todo registro representa transferência de propriedade.

A inteligência artificial deve identificar a natureza do
ato antes de interpretar seus participantes e valores.

Informações potencialmente relevantes:

- Número do registro;
- Data do registro;
- Natureza do ato;
- Área relacionada ao ato;
- Transmitentes;
- Adquirentes;
- Outros participantes;
- Valor da transação;
- Data do título ou negócio jurídico;
- Cartório relacionado à transmissão;
- Livro e folha;
- Referências a outros documentos;
- Observações.

#### Datas distintas

Um registro pode conter várias datas:

- Data do registro;
- Data da escritura;
- Data da transmissão;
- Data de pagamento de imposto;
- Data de documento anterior.

Essas datas não são semanticamente equivalentes.

A IA não deve utilizar qualquer data encontrada no texto
como data do lançamento.

#### Pessoas e seus papéis

O mesmo ato pode mencionar:

- Transmitentes;
- Adquirentes;
- Cônjuges;
- Procuradores;
- Representantes legais;
- Credores;
- Devedores;
- Outras pessoas.

A identificação de nomes não é suficiente.

É necessário interpretar a função de cada pessoa no ato.

Por exemplo, um cônjuge pode também ser transmitente.
Não deve ser automaticamente excluído da transmissão por
ter sido identificado como cônjuge.

### 3.3. Averbação

Identificador interno:

    averbacao

As averbações são frequentemente identificadas por:

    AV-1
    Av.2
    AV. 6-237
    Av: 7
    AV-7-237

Podem registrar situações como:

- Alteração de nome;
- Alteração de estado civil;
- Retificação de área;
- Desmembramento;
- Remembramento;
- Alteração de descrição do imóvel;
- Cancelamento de registro;
- Encerramento de matrícula;
- Construções;
- Alterações cadastrais;
- Outras ocorrências registrais.

Nem toda averbação representa uma transmissão de propriedade.

Entretanto, algumas averbações possuem informações
fundamentais para reconstruir a cadeia dominial.

Por isso, o cliente solicitou que todos os atos sejam
identificados, inclusive os que não representam transmissões.

#### Averbação de desmembramento

Pode informar que uma parte de um imóvel foi destacada
e deu origem a uma nova matrícula.

Exemplo:

    Matrícula 237
        |
        +-- AV-6: Desmembramento
                |
                +-- Matrícula 6.141

Nesse caso, existe uma relação documental importante entre
a matrícula original e a matrícula resultante.

O sistema precisa preservar essa relação.

#### Averbação de encerramento

Pode indicar que uma matrícula foi encerrada por motivos
como desmembramento, unificação ou outra situação registral.

ATENÇÃO:

    Matrícula encerrada != Fim de cadeia dominial

O encerramento de uma matrícula não significa que a
investigação sobre a origem documental terminou.

Uma matrícula encerrada pode possuir antecedentes que
precisam ser investigados.

## 4. Relações entre documentos e lançamentos

O documento funciona como um agrupador de atos registrais.

Representação conceitual:

    Terra Indígena
        |
        +-- Imóvel
                |
                +-- Documento registral
                        |
                        +-- Lançamento inicial
                        +-- Registro
                        +-- Averbação
                        +-- Registro
                        +-- Averbação

A reconstrução da cadeia dominial depende das referências
de origem existentes nesses documentos e lançamentos.

Exemplo:

    Matrícula 6.141
            |
            | Origem: R-5 da matrícula 237
            |
    Matrícula 237
            |
            | Documento antecedente
            |
    Transcrição anterior
            |
            | Documento antecedente
            |
    Transcrição mais antiga
            |
    Continuidade da investigação

A cadeia pode apresentar ramificações, convergências,
desmembramentos e documentos compartilhados entre imóveis.

Portanto, não deve ser necessariamente representada como
uma lista linear.

## 5. Origem documental

A origem documental é um dos componentes mais importantes
do sistema.

Ela permite identificar o documento antecedente e estabelecer
a continuidade da cadeia dominial.

Os principais campos são:

| Campo | Importância |
|---|---|
| Tipo de documento de origem | Distinguir matrícula de transcrição |
| Número | Identificar o documento antecedente |
| Cartório | Distinguir documentos com números iguais |
| Livro | Identificar corretamente o documento no acervo |
| Folha | Complementar a identificação |
| Texto da origem | Preservar a referência documental extraída |

A prioridade definida pelo responsável do projeto é:

    Tipo + Número + Cartório + Livro

A folha é complementar e pode estar ausente.

O livro possui maior relevância para a identificação da
origem do que a folha.

### 5.1. Número não é identificador universal

Uma matrícula de número 237 pode existir em vários cartórios.

Assim, não é suficiente relacionar documentos apenas
pelo número.

É necessário considerar:

- Tipo de documento;
- Número;
- Cartório;
- Livro, quando pertinente.

A IA não deve associar automaticamente documentos de
cartórios diferentes apenas porque possuem o mesmo número.

### 5.2. Múltiplas origens

Um lançamento pode possuir mais de uma origem documental.

Exemplo hipotético:

    Origem 1:
        Matrícula 100
        Livro 2
        Cartório A

    Origem 2:
        Transcrição 350
        Livro 3-A
        Cartório B

As informações de cada origem devem permanecer agrupadas.

Não se pode combinar o número da primeira origem com o
livro ou cartório da segunda.

### 5.3. Referências relativas ao cartório

Documentos frequentemente utilizam expressões como:

- Deste Cartório;
- Desta Serventia;
- Deste Registro de Imóveis;
- Cartório desta Comarca.

Essas referências podem ser resolvidas pelo contexto
documental e cadastral, desde que a associação seja segura.

Quando houver ambiguidade, a informação deve ser
encaminhada para revisão humana.

### 5.4. Cartório de origem e cartório de transmissão

São conceitos distintos.

Cartório de origem:
    Serventia relacionada ao documento registral antecedente.

Cartório de transmissão:
    Serventia relacionada ao título ou negócio jurídico,
    como um tabelionato onde foi lavrada uma escritura.

Não se deve preencher um campo com o valor do outro.

### 5.5. Compartilhamento de documentos

Quando um documento antecedente já existe no Umbelino,
o sistema pode reaproveitá-lo na reconstrução da cadeia,
observadas as regras existentes de identificação e
compartilhamento.

A IA deve fornecer informações suficientes para que
o sistema possa localizar o documento correto.

Não deve criar automaticamente associações cadastrais
ambíguas nem duplicar documentos existentes.

## 6. Fim de cadeia

O fim de cadeia é uma classificação relacionada à
investigação dominial conduzida no Umbelino.

Não corresponde a um tipo de documento ou lançamento.

Também não é sinônimo de matrícula encerrada.

Representa uma condição em que a continuidade da
investigação documental chegou a um ponto terminal,
conforme os critérios de classificação adotados pelo
sistema e a avaliação do usuário responsável.

Exemplo conceitual:

    Matrícula atual
            |
    Matrícula anterior
            |
    Transcrição anterior
            |
    Documento mais antigo
            |
    FIM DE CADEIA
    (classificação validada pelo usuário)

### 6.1. Fim de cadeia e ausência de origem

A ausência de uma referência documental no texto
não deve produzir automaticamente um fim de cadeia.

É necessário distinguir:

1. O documento efetivamente não informa uma origem;
2. A origem está presente, mas o OCR não a reconheceu;
3. A IA não conseguiu interpretar a referência;
4. A origem foi identificada, mas o documento ainda
   não foi localizado;
5. A investigação chegou efetivamente a um ponto
   considerado terminal pelo analista.

Essas situações são diferentes.

As quatro primeiras não são, isoladamente, suficientes
para declarar um fim de cadeia definitivo.

### 6.2. Representação no Umbelino

O formulário existente possui informações relacionadas a:

- Indicação de fim de cadeia;
- Tipo;
- Classificação;
- Estado;
- Observações.

Os valores possíveis dessas classificações devem ser
consultados no código e nas regras de negócio existentes.

Não devem ser inventadas novas categorias pela IA.

### 6.3. Papel da inteligência artificial

A IA pode:

- Identificar evidências relacionadas ao fim de cadeia;
- Localizar referências documentais;
- Sinalizar ausência de origem explícita;
- Indicar ambiguidades;
- Sugerir informações para revisão.

A IA não deve:

- Declarar definitivamente o fim de cadeia sem validação;
- Inferir legitimidade jurídica;
- Determinar validade de título;
- Inventar documentos antecedentes;
- Confundir encerramento de matrícula com fim de cadeia;
- Confundir ausência de extração com ausência documental.

A decisão final deve permanecer sob revisão humana.

## 7. Particularidades das áreas dos imóveis

Um documento pode apresentar várias áreas diferentes.

Exemplos:

- Área total na abertura;
- Área transmitida em determinado registro;
- Área desmembrada;
- Área remanescente;
- Área retificada;
- Área constante de cadastro rural;
- Área de documento antecedente;
- Área de imóvel confrontante.

A tarefa não é apenas reconhecer números e unidades.

É necessário determinar a função semântica da área e
sua associação ao ato correto.

### 7.1. Exemplo da matrícula 6.141

Área declarada do imóvel:

    74,6755 ha

Área mencionada em informação cadastral:

    82,6900 ha

A IA não deve substituir automaticamente a área registral
pela área cadastral apenas porque ambas aparecem no texto.

### 7.2. Exemplo da matrícula 237

Valores identificados ao longo dos atos:

    Área inicial:       169,0940 ha
    R-4:                 38,7200 ha
    R-5:                130,3740 ha
    AV-6 (destaque):     74,6755 ha
    AV-7:                94,4185 ha

Cada valor deve ser interpretado dentro do respectivo ato.

Não se deve presumir que toda área encontrada representa
a área total atual do imóvel.

### 7.3. Normalização de unidades

Documentos antigos podem utilizar formatos como:

    74 ha. 67 a. 55 ca.

Equivalente a:

    74,6755 hectares

Conversões matemáticas de unidades podem ser realizadas
deterministicamente.

Entretanto, a identificação de qual área deve ser
convertida e preenchida é uma questão semântica.

Também não se deve substituir uma área declarada no
documento por uma área calculada sem distinguir ambas.

## 8. Requisitos para extração por inteligência artificial

A extração precisa considerar diferentes níveis:

### Nível 1 — Identificação do documento

- Matrícula ou transcrição;
- Número;
- Cartório;
- Livro;
- Folha;
- Data documental.

### Nível 2 — Segmentação dos atos

- Identificação do lançamento inicial;
- Identificação dos registros;
- Identificação das averbações;
- Delimitação do conteúdo de cada ato;
- Preservação da ordem documental;
- Preservação de atos que atravessam páginas.

Uma página não corresponde necessariamente a um ato.

Um ato pode ocupar várias páginas e uma página pode
conter vários atos.

### Nível 3 — Classificação semântica

Identificar o tipo de lançamento e a natureza do ato.

Por exemplo:

    Tipo de lançamento: registro
    Natureza: compra e venda

Ou:

    Tipo de lançamento: averbação
    Natureza: desmembramento

Essas naturezas podem orientar a extração sem exigir
a criação de novos campos ou tipos no Umbelino.

### Nível 4 — Extração dos campos

Extrair somente os campos pertinentes ao ato e ao
formulário existente.

Exemplos:

- Datas;
- Pessoas;
- Áreas;
- Origens;
- Cartórios;
- Livros;
- Folhas;
- Observações.

### Nível 5 — Evidências

Sempre que possível, associar a informação extraída a:

- Página do documento;
- Trecho textual;
- Posição ou offsets;
- Ato correspondente;
- Imagem original.

Uma evidência literal demonstra que uma informação
existe no documento, mas não garante que sua
interpretação semântica esteja correta.

### Nível 6 — Normalização e validação

Utilizar código determinístico para:

- Normalização de datas;
- Conversão de unidades;
- Normalização de números;
- Validação estrutural;
- Consistência cadastral;
- Verificação de evidências;
- Prevenção de duplicidades;
- Preservação das relações entre documentos.

### Nível 7 — Revisão e importação

O usuário deve poder:

- Visualizar o documento original;
- Conferir as informações propostas;
- Corrigir valores;
- Completar informações ausentes;
- Rejeitar propostas incorretas;
- Confirmar a importação.

A extração não deve persistir automaticamente informações
não revisadas como verdades registrais.

## 9. Princípios fundamentais do projeto

1. Não inventar informações ausentes nos documentos.
2. Não criar novos campos no formulário do Umbelino.
3. Não confundir tipo de documento com tipo de lançamento.
4. Não confundir encerramento de matrícula com fim de cadeia.
5. Preservar todos os atos, inclusive os não transmissivos.
6. Preservar o contexto semântico das referências de origem.
7. Priorizar tipo, número, cartório e livro nas origens.
8. Distinguir áreas registrais de áreas cadastrais.
9. Distinguir data do ato de outras datas mencionadas.
10. Identificar corretamente os papéis das pessoas.
11. Preservar a rastreabilidade até o documento original.
12. Manter a revisão humana como etapa indispensável.
13. Não confundir ausência de informação com falha de extração.
14. Não transformar particularidades de um documento em
    regras universais sem validação.
15. Preservar compatibilidade com o contrato de extração A3
    e com os modelos de dados existentes no Umbelino.

## 10. Questão central para o desenvolvimento da IA

A dificuldade principal não está simplesmente em reconhecer
datas, números e nomes.

Está em compreender:

- A qual ato cada informação pertence;
- Qual é a função da informação dentro do ato;
- Qual documento está sendo referenciado;
- Como diferentes documentos se relacionam;
- Quais informações são necessárias para reconstruir
  a cadeia dominial;
- Quais informações exigem confirmação humana.

Por isso, um extrator de entidades convencional pode
apresentar limitações mesmo quando o reconhecimento
textual é satisfatório.

A solução tecnológica deve combinar reconhecimento
documental, segmentação, interpretação semântica,
validação e revisão humana.

A escolha entre LLM generalista, extrator especializado,
RAG, fine-tuning e regras determinísticas deve ser
orientada pela capacidade de resolver essas tarefas,
medida sobre documentos reais e referências humanas.

## 11. Base normativa geral

BRASIL. Lei nº 6.015, de 31 de dezembro de 1973.
Dispõe sobre os registros públicos e dá outras providências.

Especialmente relevantes para compreensão do domínio:

- Art. 167: registros e averbações;
- Art. 176: matrícula e identificação registral;
- Art. 195: continuidade registral;
- Art. 225: identificação e caracterização do imóvel;
- Arts. 233 a 235: cancelamento e fusão de matrículas.

Disponível em:
https://www.planalto.gov.br/ccivil_03/leis/l6015compilada.htm

A legislação deve auxiliar a compreensão do domínio,
sem substituir as regras operacionais existentes no
Umbelino ou a avaliação jurídica especializada.
