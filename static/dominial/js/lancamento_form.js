// Formulário de Lançamento - Funcionalidades
document.addEventListener('DOMContentLoaded', function() {
    // Elementos do formulário
    const tipoSelect = document.getElementById('tipo_lancamento');
    const averbacaoFields = document.getElementById('campos-averbacao');
    const registroFields = document.getElementById('campos-registro');
    const inicioMatriculaFields = document.getElementById('campos-inicio-matricula');
    const transacaoFields = document.getElementById('campos-transacao');
    
    // Função para alternar campos baseado no tipo selecionado
    function toggleFields() {
        const selectedOption = tipoSelect.options[tipoSelect.selectedIndex];
        const selectedTipo = selectedOption ? selectedOption.getAttribute('data-tipo') : '';
        const modoEdicao = document.body.classList.contains('modo-edicao');
        
        const isTranscricao = window.isTranscricao === true;
        

        
        // Esconder todos os campos primeiro
        averbacaoFields.classList.add('hidden');
        registroFields.classList.add('hidden');
        inicioMatriculaFields.classList.add('hidden');
        transacaoFields.classList.add('hidden');
        
        // Desabilitar campos hidden para evitar validação HTML
        averbacaoFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = true);
        registroFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = true);
        inicioMatriculaFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = true);
        transacaoFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = true);
        
        // Controlar visibilidade do campo de número simples (input)
        const numeroSimplesField = document.querySelector('.numero-simples-field');
        if (numeroSimplesField) {
            if (selectedTipo === 'inicio_matricula') {
                // Ocultar o campo de número simples para início de matrícula
                numeroSimplesField.style.display = 'none';
            } else {
                // Mostrar o campo para outros tipos
                numeroSimplesField.style.display = 'block';
                
                // Apenas adicionar indicador visual de obrigatório (sem destacar em vermelho)
                if (selectedTipo === 'registro' || selectedTipo === 'averbacao') {
                    // Adicionar indicador visual de obrigatório
                    const label = numeroSimplesField.querySelector('label') || numeroSimplesField.previousElementSibling;
                    if (label && !label.querySelector('.required-indicator')) {
                        const indicator = document.createElement('span');
                        indicator.className = 'required-indicator';
                        indicator.textContent = ' *';
                        indicator.style.color = '#ff6b6b';
                        indicator.style.fontWeight = 'bold';
                        label.appendChild(indicator);
                    }
                } else {
                    // Remover indicador visual
                    const label = numeroSimplesField.querySelector('label') || numeroSimplesField.previousElementSibling;
                    if (label) {
                        const indicator = label.querySelector('.required-indicator');
                        if (indicator) {
                            indicator.remove();
                        }
                    }
                }
            }
        }
        
        // Mostrar campos baseado no tipo selecionado
        if (selectedTipo === 'averbacao') {
            averbacaoFields.classList.remove('hidden');
            averbacaoFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = false);
            
            // Para transcrições, sempre mostrar bloco de transmissão
            if (isTranscricao) {
                transacaoFields.classList.remove('hidden');
                transacaoFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = false);
            }
        } else if (selectedTipo === 'registro') {
            registroFields.classList.remove('hidden');
            transacaoFields.classList.remove('hidden');
            registroFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = false);
            transacaoFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = false);
        } else if (selectedTipo === 'inicio_matricula') {
            inicioMatriculaFields.classList.remove('hidden');
            inicioMatriculaFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = false);
            
            // Para transcrições, sempre mostrar bloco de transmissão
            if (isTranscricao) {
                transacaoFields.classList.remove('hidden');
                transacaoFields.querySelectorAll('input, select, textarea').forEach(field => field.disabled = false);
            }
            
            // Não exibir bloco de transação para início de matrícula de matrícula
            // Aplicar automaticamente a sigla da matrícula
            if (typeof gerarNumeroLancamento === 'function') {
                gerarNumeroLancamento();
            }
            
            // Ativar sugestões inteligentes para cartório da origem
            ativarSugestoesCartorioOrigem();
        } else {
            // Desativar sugestões quando não for início de matrícula
            desativarSugestoesCartorioOrigem();
        }
    }
    
    // Inicializar campos após um pequeno delay para garantir que o DOM está pronto
    setTimeout(() => {
        toggleFields();
        
        // Verificar se há erro de número duplicado e destacar o campo
        const numeroLancamentoError = document.querySelector('input[name="numero_lancamento_simples"]');
        const form = document.getElementById('lancamento-form');
        if (numeroLancamentoError && form && form.dataset.numeroLancamentoError === 'true') {
            numeroLancamentoError.style.border = '2px solid #ff6b6b';
            numeroLancamentoError.style.backgroundColor = '#fff5f5';
        }
        
        // Preencher automaticamente o número do lançamento com a sigla da matrícula
        const siglaMatriculaInput = document.querySelector('input[name="sigla_matricula"]');
        const numeroCompletoInput = document.getElementById('numero_lancamento');
        
        if (siglaMatriculaInput && numeroCompletoInput && !numeroCompletoInput.value) {
            let siglaMatricula = siglaMatriculaInput.value;
            // Não adicionar prefixo automaticamente - usar o que já está no documento
            numeroCompletoInput.value = siglaMatricula;
        }
        
        // Extrair número do lançamento no modo de edição
        if (document.body.classList.contains('modo-edicao')) {
            const numeroSimplesInput = document.getElementById('numero_lancamento_simples');
            const numeroCompletoInput = document.getElementById('numero_lancamento');
            const tipoSelect = document.getElementById('tipo_lancamento');
            
            if (numeroSimplesInput && numeroCompletoInput && tipoSelect) {
                const siglaCompleta = numeroCompletoInput.value;
                const selectedOption = tipoSelect.options[tipoSelect.selectedIndex];
                const selectedTipo = selectedOption ? selectedOption.getAttribute('data-tipo') : '';
                
                if (siglaCompleta && selectedTipo) {
                    function removerSufixoDoDocumento(texto) {
                        let numero = texto.trim();
                        const siglaMatriculaInput = document.querySelector('input[name="sigla_matricula"]');
                        const siglaMatricula = siglaMatriculaInput
                            ? siglaMatriculaInput.value.trim() : '';
                        const sufixoExato = siglaMatricula ? ` ${siglaMatricula}` : '';

                        // O número do documento pode não ter prefixo M/T
                        // ("R1 237"). Remover o sufixo exato evita transformar
                        // o simples em "1 237" e depois gerar "AV1 237 237".
                        if (sufixoExato && numero.endsWith(sufixoExato)) {
                            return numero.slice(0, -sufixoExato.length).trim();
                        }

                        // Compatibilidade com compostos legados cuja sigla no
                        // fim não coincide exatamente com o hidden atual.
                        const indexM = numero.indexOf('M');
                        const indexT = numero.indexOf('T');
                        if (indexM > 0 && (indexT === -1 || indexM < indexT)) {
                            numero = numero.substring(0, indexM);
                        } else if (indexT > 0 && (indexM === -1 || indexT < indexM)) {
                            numero = numero.substring(0, indexT);
                        }
                        return numero.trim();
                    }

                    let numero = '';
                    if (selectedTipo === 'averbacao' && siglaCompleta.startsWith('AV')) {
                        // Para averbação: AV + número + sigla_matricula
                        numero = removerSufixoDoDocumento(siglaCompleta.substring(2));
                    } else if (selectedTipo === 'registro' && siglaCompleta.startsWith('R')) {
                        // Para registro: R + número + sigla_matricula
                        numero = removerSufixoDoDocumento(siglaCompleta.substring(1));
                    }
                    numeroSimplesInput.value = numero;
                }
            }
        }
    }, 100);
    
    // Adicionar listener para mudanças no tipo
    if (tipoSelect) {
        tipoSelect.addEventListener('change', toggleFields);
    }
    
    // Configurar geração automática do número do lançamento
    const numeroSimplesInput = document.getElementById('numero_lancamento_simples');
    const numeroCompletoInput = document.getElementById('numero_lancamento');
    
    if (numeroSimplesInput && numeroCompletoInput) {
        // Função para gerar a sigla completa
        window.gerarNumeroLancamento = function() {
            const numero = numeroSimplesInput.value.trim();
            const selectedOption = tipoSelect.options[tipoSelect.selectedIndex];
            const selectedTipo = selectedOption ? selectedOption.getAttribute('data-tipo') : '';
            
            // Obter a sigla da matrícula/transcrição do imóvel
            const siglaMatriculaInput = document.querySelector('input[name="sigla_matricula"]');
            let siglaMatricula = siglaMatriculaInput ? siglaMatriculaInput.value : '';
            
            // Usar a sigla como está no documento (não adicionar prefixo automaticamente)
            
            if (selectedTipo === 'inicio_matricula') {
                // Para início de matrícula, aplicar automaticamente a sigla da matrícula
                numeroCompletoInput.value = siglaMatricula;
            } else if (numero && selectedTipo) {
                let sigla = '';
                
                if (selectedTipo === 'averbacao') {
                    sigla = `AV${numero} ${siglaMatricula}`;
                } else if (selectedTipo === 'registro') {
                    sigla = `R${numero} ${siglaMatricula}`;
                }
                
                numeroCompletoInput.value = sigla;
            } else if (selectedTipo && siglaMatricula) {
                // Se não há número simples mas há tipo selecionado, deixar vazio para o usuário preencher
                numeroCompletoInput.value = '';
            } else {
                numeroCompletoInput.value = '';
            }
        };
        
        // Adicionar listeners
        numeroSimplesInput.addEventListener('input', window.gerarNumeroLancamento);
        if (tipoSelect) {
            tipoSelect.addEventListener('change', window.gerarNumeroLancamento);
        }
    }
    
    // Configurar autocomplete para pessoas existentes e adicionar listeners para novos campos
    setupPessoaAutocomplete();
    
    // Configurar autocomplete para origens existentes
    setupOrigemAutocomplete();
    
    // Autocomplete para cartório principal
    const cartorioInput = document.getElementById('cartorio_nome');
    const cartorioHidden = document.getElementById('cartorio');
    const cartorioSuggestions = document.querySelector('.cartorio-suggestions');
    
    if (cartorioInput && cartorioHidden && cartorioSuggestions) {
        setupCartorioAutocomplete(cartorioInput, cartorioHidden, cartorioSuggestions);
    }
    
    // Autocomplete para cartório de transação
            const cartorioTransacaoInput = document.getElementById('cartorio_transmissao_nome');
        const cartorioTransacaoHidden = document.getElementById('cartorio_transmissao');
            const cartorioTransacaoSuggestions = document.querySelector('.cartorio-transmissao-suggestions');
    
    if (cartorioTransacaoInput && cartorioTransacaoHidden && cartorioTransacaoSuggestions) {
        setupCartorioAutocomplete(cartorioTransacaoInput, cartorioTransacaoHidden, cartorioTransacaoSuggestions);
    }
    
    // Autocomplete para cartório da origem (início de matrícula)
    const cartorioOrigemInicioInput = document.getElementById('cartorio_origem_nome_inicio');
    const cartorioOrigemInicioHidden = document.getElementById('cartorio_origem_inicio');
    const cartorioOrigemInicioSuggestions = document.querySelector('.cartorio-origem-inicio-suggestions');
    
    if (cartorioOrigemInicioInput && cartorioOrigemInicioHidden && cartorioOrigemInicioSuggestions) {
        setupCartorioAutocomplete(cartorioOrigemInicioInput, cartorioOrigemInicioHidden, cartorioOrigemInicioSuggestions, { somenteCri: true });
    }
    
    // Adicionar listener para capturar envio do formulário
    const form = document.getElementById('lancamento-form');
    if (form) {
        form.addEventListener('submit', function(e) { if ((document.querySelector('input[name="_descartar_ato"]') || {}).checked) return;  // "não lançar" (revisão OCR) descarta ato incompleto — P1 Greptile
            // Verificar se todos os campos obrigatórios estão preenchidos
            const requiredFields = form.querySelectorAll('[required]');
            let hasError = false;
            
            requiredFields.forEach(field => {
                if (!field.value.trim()) {
                    hasError = true;
                }
            });
            
            // CORREÇÃO: Validar cartórios das origens
            const cartorioOrigemInputs = document.querySelectorAll('.cartorio-origem-nome');
            const cartorioOrigemHiddens = document.querySelectorAll('.cartorio-origem-id');
            
            for (let i = 0; i < cartorioOrigemInputs.length; i++) {
                const input = cartorioOrigemInputs[i];
                const hidden = cartorioOrigemHiddens[i];
                
                if (input.value.trim() && !hidden.value.trim()) {
                    // Usuário digitou um nome mas não selecionou da lista
                    hasError = true;
                    input.classList.add('error');
                    input.focus();
                    
                    // Mostrar mensagem de erro
                    alert(`❌ Cartório inválido na origem ${i+1}: "${input.value}". Selecione um cartório da lista. Não é possível criar novos cartórios.`);
                    
                    e.preventDefault();
                    return false;
                }
            }
            
            // Validação específica para número simples em registro e averbação
            const selectedOption = tipoSelect.options[tipoSelect.selectedIndex];
            const selectedTipo = selectedOption ? selectedOption.getAttribute('data-tipo') : '';
            const numeroSimplesValue = numeroSimplesInput ? numeroSimplesInput.value.trim() : '';
            
            if ((selectedTipo === 'registro' || selectedTipo === 'averbacao') && !numeroSimplesValue) {
                hasError = true;
                
                // Mostrar mensagem de erro
                alert('Para lançamentos do tipo "Registro" e "Averbação", é obrigatório preencher o campo "Número" (ex: 1, 5, etc.)');
                
                // Destacar o campo
                if (numeroSimplesInput) {
                    numeroSimplesInput.style.borderColor = 'red';
                    numeroSimplesInput.focus();
                }
                
                e.preventDefault();
                return false;
            }
            
            if (hasError) {
                e.preventDefault();
                return false;
            }
        });
    }
});

// Função para remover pessoa
function removePessoa(button) {
    const pessoaItem = button.closest('.pessoa-item');
    if (pessoaItem) {
        pessoaItem.remove();
    }
}

// Função para adicionar transmitente
function adicionarTransmitente() {
    // Procurar por todos os containers possíveis e usar o primeiro que estiver visível
    const containers = [
        'transmitentes-container-registro',
        'transmitentes-container-averbacao', 
        'transmitentes-container-inicio',
        'transmitentes-container'
    ];
    
    let container = null;
    for (const containerId of containers) {
        const element = document.getElementById(containerId);
        if (element && !element.closest('.hidden')) {
            container = element;
            break;
        }
    }
    
    if (!container) {
        return;
    }
    const pessoaDiv = document.createElement('div');
    pessoaDiv.className = 'pessoa-item';
    pessoaDiv.innerHTML = `
        <div class="pessoa-input-group">
            <div class="autocomplete-container">
                <input type="text" name="transmitente_nome[]" class="transmitente-nome" placeholder="Digite o nome do transmitente" autocomplete="off" tabindex="0">
                <input type="hidden" name="transmitente[]" class="transmitente-id">
                <div class="autocomplete-suggestions transmitente-suggestions"></div>
            </div>
            <button type="button" class="btn btn-sm btn-danger remove-pessoa" onclick="removePessoa(this)" tabindex="0">×</button>
        </div>
    `;
    container.appendChild(pessoaDiv);
    
    // Configurar autocomplete para o novo campo
    const newInput = pessoaDiv.querySelector('.transmitente-nome');
    const newHidden = pessoaDiv.querySelector('.transmitente-id');
    const newSuggestions = pessoaDiv.querySelector('.transmitente-suggestions');
    setupPessoaAutocompleteField(newInput, newHidden, newSuggestions, 'transmitente');
}

// Função para adicionar adquirente
function adicionarAdquirente() {
    // Procurar por todos os containers possíveis e usar o primeiro que estiver visível
    const containers = [
        'adquirentes-container-registro',
        'adquirentes-container-averbacao', 
        'adquirentes-container-inicio',
        'adquirentes-container'
    ];
    
    let container = null;
    for (const containerId of containers) {
        const element = document.getElementById(containerId);
        if (element && !element.closest('.hidden')) {
            container = element;
            break;
        }
    }
    
    if (!container) {
        return;
    }
    const pessoaDiv = document.createElement('div');
    pessoaDiv.className = 'pessoa-item';
    pessoaDiv.innerHTML = `
        <div class="pessoa-input-group">
            <div class="autocomplete-container">
                <input type="text" name="adquirente_nome[]" class="adquirente-nome" placeholder="Digite o nome do adquirente" autocomplete="off" tabindex="0">
                <input type="hidden" name="adquirente[]" class="adquirente-id">
                <div class="autocomplete-suggestions adquirente-suggestions"></div>
            </div>
            <button type="button" class="btn btn-sm btn-danger remove-pessoa" onclick="removePessoa(this)" tabindex="0">×</button>
        </div>
    `;
    container.appendChild(pessoaDiv);
    
    // Configurar autocomplete para o novo campo
    const newInput = pessoaDiv.querySelector('.adquirente-nome');
    const newHidden = pessoaDiv.querySelector('.adquirente-id');
    const newSuggestions = pessoaDiv.querySelector('.adquirente-suggestions');
    setupPessoaAutocompleteField(newInput, newHidden, newSuggestions, 'adquirente');
}

// Função para configurar autocomplete de pessoa
function setupPessoaAutocompleteField(input, hidden, suggestions, tipo) {
    let currentIndex = -1;
    let currentSuggestions = [];
    
    input.addEventListener('input', function() {
        const query = this.value.trim();
        if (query.length < 2) {
            suggestions.style.display = 'none';
            currentIndex = -1;
            return;
        }
        
        fetch(`/dominial/pessoa-autocomplete/?q=${encodeURIComponent(query)}`)
            .then(response => response.json())
            .then(data => {
                suggestions.innerHTML = '';
                currentSuggestions = data.results || [];
                currentIndex = -1;
                
                if (currentSuggestions.length > 0) {
                    currentSuggestions.forEach((pessoa, index) => {
                        const div = document.createElement('div');
                        div.className = 'autocomplete-suggestion';
                        div.textContent = pessoa.nome;
                        div.setAttribute('data-index', index);
                        div.addEventListener('click', function() {
                            selectSuggestion(index);
                        });
                        suggestions.appendChild(div);
                    });
                    suggestions.style.display = 'block';
                } else {
                    suggestions.style.display = 'none';
                }
            })
            .catch(error => {
                console.error('Erro ao buscar pessoas:', error);
                suggestions.style.display = 'none';
                currentIndex = -1;
            });
    });
    
    // Função para selecionar uma sugestão
    function selectSuggestion(index) {
        if (index >= 0 && index < currentSuggestions.length) {
            const pessoa = currentSuggestions[index];
            input.value = pessoa.nome;
            hidden.value = pessoa.id;
            suggestions.style.display = 'none';
            currentIndex = -1;
        }
    }
    
    // Navegação com teclado
    input.addEventListener('keydown', function(e) {
        if (suggestions.style.display === 'none' || currentSuggestions.length === 0) {
            return;
        }
        
        switch(e.key) {
            case 'ArrowDown':
                e.preventDefault();
                currentIndex = Math.min(currentIndex + 1, currentSuggestions.length - 1);
                updateHighlight();
                break;
            case 'ArrowUp':
                e.preventDefault();
                currentIndex = Math.max(currentIndex - 1, -1);
                updateHighlight();
                break;
            case 'Enter':
                e.preventDefault();
                if (currentIndex >= 0) {
                    selectSuggestion(currentIndex);
                }
                break;
            case 'Escape':
                e.preventDefault();
                suggestions.style.display = 'none';
                currentIndex = -1;
                break;
        }
    });
    
    // Função para atualizar o destaque da sugestão
    function updateHighlight() {
        const suggestionElements = suggestions.querySelectorAll('.autocomplete-suggestion');
        suggestionElements.forEach((element, index) => {
            if (index === currentIndex) {
                element.classList.add('highlighted');
                element.scrollIntoView({ block: 'nearest' });
            } else {
                element.classList.remove('highlighted');
            }
        });
    }
    
    // Esconder sugestões quando clicar fora
    document.addEventListener('click', function(e) {
        if (!input.contains(e.target) && !suggestions.contains(e.target)) {
            suggestions.style.display = 'none';
            currentIndex = -1;
        }
    });
}

// Função para configurar autocomplete de cartório
function setupCartorioAutocomplete(input, hidden, suggestions, opcoes = {}) {
    let currentIndex = -1;
    let currentSuggestions = [];

    // Expõe setter para mostrarSugestoesCartorioOrigem sincronizar o estado
    // de teclado quando renderiza a lista de "mais usados" (issue #227 r1 — F4).
    suggestions._setCurrentSuggestions = function(items) {
        currentSuggestions = items;
        currentIndex = -1;
    };

    input.addEventListener('input', function() {
        const query = this.value.trim();
        if (query.length < 2) {
            suggestions.style.display = 'none';
            currentIndex = -1;
            // Limpar campo hidden se não há seleção válida
            hidden.value = '';
            // Campo vazio com foco + somenteCri → recarregar "mais usados"
            // (issue #227 r1 — F2: apagar texto deve mostrar histórico CRI)
            if (query.length === 0 && opcoes.somenteCri) {
                const imovelId = obterImovelIdDaUrl();
                if (imovelId) {
                    fetch(`/dominial/cartorio-autocomplete/?imovel_id=${imovelId}&sugestoes=true&somente_cri=true`)
                        .then(r => r.json())
                        .then(data => {
                            const items = data.results || [];
                            if (items.length > 0 && !input.value.trim()) {
                                suggestions.innerHTML = '';
                                currentSuggestions = items;
                                currentIndex = -1;
                                items.forEach((cartorio, idx) => {
                                    const div = document.createElement('div');
                                    div.className = 'autocomplete-suggestion sugestao';
                                    preencherSugestaoCartorio(div, cartorio);
                                    div.setAttribute('data-index', idx);
                                    div.addEventListener('click', function() { selectCartorioSuggestion(idx); });
                                    suggestions.appendChild(div);
                                });
                                suggestions.style.display = 'block';
                                suggestions.style.zIndex = '9999';
                            }
                        })
                        .catch(() => {});
                }
            }
            return;
        }
        
        let url = `/dominial/cartorio-autocomplete/?q=${encodeURIComponent(query)}`;
        if (opcoes.somenteCri) {
            url += '&somente_cri=true';
        }
        // Issue #227 r4 — P1 (Greptile): guarda de resposta obsoleta.
        // Capturar o valor do input ANTES do fetch e descartar a resposta
        // atrasada se o campo já mudou (usuário apagou/digitou outra coisa).
        const queryNoFetch = input.value;
        fetch(url)
            .then(response => response.json())
            .then(data => {
                // Descartar resposta obsoleta antes de tocar no DOM.
                if (input.value !== queryNoFetch) return;
                suggestions.innerHTML = '';
                currentSuggestions = data.results || [];
                currentIndex = -1;
                
                if (currentSuggestions.length > 0) {
                    currentSuggestions.forEach((cartorio, index) => {
                        const div = document.createElement('div');
                        div.className = 'autocomplete-suggestion';
                        preencherSugestaoCartorio(div, cartorio);
                        div.setAttribute('data-index', index);
                        div.addEventListener('click', function() {
                            selectCartorioSuggestion(index);
                        });
                        suggestions.appendChild(div);
                    });
                    suggestions.style.display = 'block';
                } else {
                    suggestions.style.display = 'none';
                    // Mostrar mensagem de "Nenhum cartório encontrado"
                    const noResultsDiv = document.createElement('div');
                    noResultsDiv.className = 'autocomplete-suggestion no-results';
                    noResultsDiv.textContent = 'Nenhum cartório encontrado. Digite para buscar...';
                    suggestions.appendChild(noResultsDiv);
                    suggestions.style.display = 'block';
                }
            })
            .catch(error => {
                console.error('Erro ao buscar cartórios:', error);
                suggestions.style.display = 'none';
                currentIndex = -1;
            });
    });
    
    // Função para selecionar uma sugestão de cartório
    function selectCartorioSuggestion(index) {
        if (index >= 0 && index < currentSuggestions.length) {
            const cartorio = currentSuggestions[index];
            input.value = cartorio.nome;
            hidden.value = cartorio.id;
            suggestions.style.display = 'none';
            currentIndex = -1;
            // Remover classe de erro se existir
            input.classList.remove('error');
        }
    }
    
    // Navegação com teclado
    input.addEventListener('keydown', function(e) {
        if (suggestions.style.display === 'none' || currentSuggestions.length === 0) {
            return;
        }
        
        switch(e.key) {
            case 'ArrowDown':
                e.preventDefault();
                currentIndex = Math.min(currentIndex + 1, currentSuggestions.length - 1);
                updateCartorioHighlight();
                break;
            case 'ArrowUp':
                e.preventDefault();
                currentIndex = Math.max(currentIndex - 1, -1);
                updateCartorioHighlight();
                break;
            case 'Enter':
                e.preventDefault();
                if (currentIndex >= 0) {
                    selectCartorioSuggestion(currentIndex);
                }
                break;
            case 'Escape':
                e.preventDefault();
                suggestions.style.display = 'none';
                currentIndex = -1;
                break;
        }
    });
    
    // Função para atualizar o destaque da sugestão de cartório
    function updateCartorioHighlight() {
        const suggestionElements = suggestions.querySelectorAll('.autocomplete-suggestion:not(.no-results)');
        suggestionElements.forEach((element, index) => {
            if (index === currentIndex) {
                element.classList.add('highlighted');
                element.scrollIntoView({ block: 'nearest' });
            } else {
                element.classList.remove('highlighted');
            }
        });
    }
    
    // Validar quando o usuário terminar de digitar
    input.addEventListener('blur', function() {
        setTimeout(() => {
            if (this.value.trim() && !hidden.value) {
                // Usuário digitou algo mas não selecionou da lista
                this.classList.add('error');
                this.setAttribute('title', 'Selecione um cartório da lista. Não é possível criar novos cartórios.');
            } else {
                this.classList.remove('error');
                this.removeAttribute('title');
            }
        }, 200);
    });
    
    // Esconder sugestões quando clicar fora
    document.addEventListener('click', function(e) {
        if (!input.contains(e.target) && !suggestions.contains(e.target)) {
            suggestions.style.display = 'none';
        }
    });
}

// Função para configurar autocomplete geral de pessoas
function setupPessoaAutocomplete() {
    const transmitenteInputs = document.querySelectorAll('.transmitente-nome');
    const adquirenteInputs = document.querySelectorAll('.adquirente-nome');
    
    transmitenteInputs.forEach((input, index) => {
        const hidden = document.querySelectorAll('.transmitente-id')[index];
        const suggestions = document.querySelectorAll('.transmitente-suggestions')[index];
        if (input && hidden && suggestions) {
            setupPessoaAutocompleteField(input, hidden, suggestions, 'transmitente');
        }
    });
    
    adquirenteInputs.forEach((input, index) => {
        const hidden = document.querySelectorAll('.adquirente-id')[index];
        const suggestions = document.querySelectorAll('.adquirente-suggestions')[index];
        if (input && hidden && suggestions) {
            setupPessoaAutocompleteField(input, hidden, suggestions, 'adquirente');
        }
    });
}

// Função para remover origem
function removeOrigem(button) {
    const origemItem = button.closest('.origem-item');
    const origemIndex = origemItem.getAttribute('data-origem-index');

    // Remover o item de origem
    origemItem.remove();

    // Remover o container de fim de cadeia se existir
    const fimCadeiaContainer = document.getElementById(`fim-cadeia-origem-container_${origemIndex}`);
    if (fimCadeiaContainer) {
        fimCadeiaContainer.remove();
    }

    // Issue #167 (Codex review P2): remover também o badge "M anterior
    // vinculada" órfão. Sem isso, deletar uma linha deixa o badge visível
    // e a futura reutilização do mesmo `index` atualiza o badge antigo.
    const mAnteriorBadge = document.getElementById(`m-anterior-info-${origemIndex}`);
    if (mAnteriorBadge) {
        mAnteriorBadge.remove();
    }

    // Realinhar os checkboxes `fim_cadeia[]` com a nova ordem das origens, para
    // o array do POST não ficar com índices furados no re-render de erro
    // (issue #162 rodada 2).
    if (typeof renumerarCheckboxesFimCadeia === 'function') {
        renumerarCheckboxesFimCadeia();
    }
}

// Função para adicionar origem
function adicionarOrigem() {
    const container = document.getElementById('origens-container');
    if (!container) {
        return;
    }
    
    // Encontrar o próximo índice de ID realmente livre. Não dá para usar a
    // contagem de linhas: remover uma linha do meio deixa um buraco nos IDs
    // (removeOrigem não renumera os elementos), e a contagem reaproveitaria um
    // índice ainda em uso, duplicando IDs no DOM. Gap-scan igual ao
    // adicionarOrigemSimples de origem_simples.js (issue #162).
    let newIndex = 0;
    while (
        document.getElementById(`origem_completa_${newIndex}`) ||
        document.getElementById(`fim-cadeia-origem-container_${newIndex}`)
    ) {
        newIndex++;
    }
    
    const origemDiv = document.createElement('div');
    origemDiv.className = 'origem-item';
    origemDiv.innerHTML = `
        <div class="form-group origem-field">
            <input type="text" name="origem_completa[]" id="origem_completa_${newIndex}" class="origem-texto" 
                   placeholder="Ex: Número do registro anterior, descrição, etc." required>
        </div>
        <div class="form-group cartorio-field">
            <div class="autocomplete-container">
                <input type="text" name="cartorio_origem_nome[]" id="cartorio_origem_nome_${newIndex}" class="cartorio-origem-nome" 
                       placeholder="Digite o nome do cartório" autocomplete="off" required>
                <input type="hidden" name="cartorio_origem[]" id="cartorio_origem_${newIndex}" class="cartorio-origem-id">
                <div class="autocomplete-suggestions cartorio-origem-suggestions"></div>
            </div>
        </div>
        <div class="form-group livro-field">
            <input type="text" name="livro_origem[]" id="livro_origem_${newIndex}" class="livro-origem" 
                   placeholder="Ex: 1, 2, A, etc.">
        </div>
        <div class="form-group folha-field">
            <input type="text" name="folha_origem[]" id="folha_origem_${newIndex}" class="folha-origem" 
                   placeholder="Ex: 1, 2, A, etc.">
        </div>
        <div class="form-group fim-cadeia-field">
            <div class="fim-cadeia-toggle-container">
                <input type="checkbox" name="fim_cadeia[]" id="fim_cadeia_${newIndex}" 
                       class="fim-cadeia-toggle" value="${newIndex}">
                <label for="fim_cadeia_${newIndex}" class="fim-cadeia-label">
                </label>
            </div>
        </div>
        <button type="button" class="btn btn-sm btn-danger remove-origem" onclick="removeOrigem(this)" title="Remover origem">×</button>
    `;
    container.appendChild(origemDiv);
    
    // Adicionar container de fim de cadeia para esta origem
    const fimCadeiaContainer = document.createElement('div');
    fimCadeiaContainer.className = 'fim-cadeia-origem-container';
    fimCadeiaContainer.id = `fim-cadeia-origem-container_${newIndex}`;
    fimCadeiaContainer.style.display = 'none';
    
    fimCadeiaContainer.innerHTML = `
        <div class="grid-2">
            <div class="form-group">
                <label for="tipo_fim_cadeia_${newIndex}">Tipo do Fim de Cadeia *</label>
                <select name="tipo_fim_cadeia[]" id="tipo_fim_cadeia_${newIndex}" class="form-control tipo-fim-cadeia-select">
                    <option value="">Selecione o tipo...</option>
                    <option value="destacamento_publico">Destacamento do Patrimônio Público</option>
                    <option value="outra">Outra</option>
                    <option value="sem_origem">Sem Origem</option>
                </select>
            </div>
            
            <div class="form-group">
                <label for="classificacao_fim_cadeia_${newIndex}">Classificação do Fim de Cadeia *</label>
                <select name="classificacao_fim_cadeia[]" id="classificacao_fim_cadeia_${newIndex}" class="form-control classificacao-fim-cadeia-select">
                    <option value="">Selecione a classificação...</option>
                    <option value="origem_lidima">Imóvel com Origem Lídima</option>
                    <option value="sem_origem">Imóvel sem Origem</option>
                    <option value="inconclusa">Situação Inconclusa</option>
                </select>
            </div>
        </div>

        <!-- Campos de destacamento do patrimônio público (aparecem quando tipo = 'destacamento_publico') -->
        ${typeof montarBlocoDestacamento === 'function' ? montarBlocoDestacamento(newIndex, false) : ''}

        <!-- Campo de especificação (aparece quando tipo = 'outra') -->
        <div class="form-group especificacao-container" id="especificacao-container_${newIndex}" style="display: none;">
            <label for="especificacao_fim_cadeia_${newIndex}">Especificação *</label>
            <textarea name="especificacao_fim_cadeia[]" id="especificacao_fim_cadeia_${newIndex}" class="form-control especificacao-fim-cadeia"
                      placeholder="Detalhe a especificação..."></textarea>
        </div>
    `;
    
    container.appendChild(fimCadeiaContainer);
    
    // Configurar autocomplete para o novo campo de cartório (issue #227: só CRI)
    // Issue #227 r2 — P2: usar ligarBuscaCartorioOrigem para registrar no WeakSet
    // e evitar duplicação de listeners se ativarSugestoesCartorioOrigem rodar depois.
    const newInput = origemDiv.querySelector(`#cartorio_origem_nome_${newIndex}`);
    if (newInput && typeof ligarBuscaCartorioOrigem === 'function') {
        ligarBuscaCartorioOrigem(newInput);
    }
    
    // Configurar toggle de fim de cadeia para a nova origem
    const newToggle = origemDiv.querySelector(`#fim_cadeia_${newIndex}`);
    setupFimCadeiaTogglePorOrigem(newToggle);
    
    // Configurar select de tipo para a nova origem
    const newTipoSelect = fimCadeiaContainer.querySelector(`#tipo_fim_cadeia_${newIndex}`);
    setupTipoFimCadeiaSelectPorOrigem(newTipoSelect);

    // Realinhar os `value` dos checkboxes `fim_cadeia[]` com a posição atual de
    // cada linha — igual ao remover — para o POST não sair com índices furados
    // ou duplicados depois de remover+adicionar (issue #162 rodada 3).
    if (typeof renumerarCheckboxesFimCadeia === 'function') {
        renumerarCheckboxesFimCadeia();
    }
}

// Helper idempotente: liga busca por digitação no campo de origem (issue #227 r1).
// Usa WeakSet (não data-*) porque cloneNode copia atributos mas não listeners —
// um clone herdaria a marca sem ter o listener se usássemos data-*.
const _inputsBuscaLigados = new WeakSet();

function ligarBuscaCartorioOrigem(input) {
    if (!input || _inputsBuscaLigados.has(input)) return;
    const container = input.closest('.autocomplete-container');
    if (!container) return;
    const hidden = container.querySelector('.cartorio-origem-id');
    const suggestions = container.querySelector('.cartorio-origem-suggestions');
    if (!hidden || !suggestions) return;
    setupCartorioAutocomplete(input, hidden, suggestions, { somenteCri: true });
    _inputsBuscaLigados.add(input);
}

// Função para configurar autocomplete geral de origens (issue #227: só CRI)
function setupOrigemAutocomplete() {
    // Configurar autocomplete para todos os campos de cartório de origem
    const cartorioOrigemInputs = document.querySelectorAll('.cartorio-origem-nome');
    
    cartorioOrigemInputs.forEach((input, index) => {
        ligarBuscaCartorioOrigem(input);
    });
}

// Função para ativar sugestões inteligentes do cartório da origem
function ativarSugestoesCartorioOrigem() {
    console.log('Ativando sugestões do cartório da origem...');
    const cartorioOrigemInputs = document.querySelectorAll('.cartorio-origem-nome');
    console.log('Campos de cartório encontrados:', cartorioOrigemInputs.length);
    
    cartorioOrigemInputs.forEach((input, index) => {
        const hidden = input.closest('.autocomplete-container').querySelector('.cartorio-origem-id');
        const suggestions = input.closest('.autocomplete-container').querySelector('.cartorio-origem-suggestions');
        
        console.log(`Campo ${index}:`, { input: !!input, hidden: !!hidden, suggestions: !!suggestions });
        
        if (input && hidden && suggestions) {
            // Adicionar classe para identificar que está em modo sugestões
            input.classList.add('sugestoes-ativas');
            
            // Mostrar sugestões quando o campo recebe foco (se estiver vazio)
            input.addEventListener('focus', function() {
                console.log('Campo de cartório recebeu foco, valor:', this.value);
                if (!this.value.trim()) {
                    console.log('Mostrando sugestões...');
                    // Usar setTimeout para evitar conflitos com outros scripts
                    setTimeout(() => {
                        mostrarSugestoesCartorioOrigem(this, hidden, suggestions);
                    }, 100);
                }
            });
            
            // Também mostrar sugestões no clique
            input.addEventListener('click', function() {
                console.log('Campo de cartório clicado, valor:', this.value);
                if (!this.value.trim()) {
                    console.log('Mostrando sugestões no clique...');
                    setTimeout(() => {
                        mostrarSugestoesCartorioOrigem(this, hidden, suggestions);
                    }, 100);
                }
            });

            // Reinstala busca por digitação (issue #227 r1 — fluxo A).
            // cloneNode do desativarSugestoesCartorioOrigem remove TODOS os
            // listeners, incluindo o `input` do setupCartorioAutocomplete;
            // ligarBuscaCartorioOrigem é idempotente (WeakSet) e reinstala
            // só se o input não tiver a busca ligada ainda.
            if (typeof ligarBuscaCartorioOrigem === 'function') {
                ligarBuscaCartorioOrigem(input);
            }

            // Modificar o placeholder para indicar sugestões
            input.placeholder = 'Digite o nome do cartório ou clique para ver sugestões';
            console.log('Sugestões ativadas para campo', index);
        }
    });
}

// Função para desativar sugestões inteligentes do cartório da origem
function desativarSugestoesCartorioOrigem() {
    const cartorioOrigemInputs = document.querySelectorAll('.cartorio-origem-nome');
    
    cartorioOrigemInputs.forEach((input) => {
        // Remover classe de sugestões ativas
        input.classList.remove('sugestoes-ativas');
        
        // Restaurar placeholder original
        input.placeholder = 'Digite o nome do cartório';
        
        // Remover event listeners de sugestões (se existirem)
        const newInput = input.cloneNode(true);
        input.parentNode.replaceChild(newInput, input);

        // Issue #227 r2 — P2: reinstalar busca no input clonado (registro/Averbação
        // ficam sem busca após desativar). ligarBuscaCartorioOrigem é idempotente (WeakSet).
        if (typeof ligarBuscaCartorioOrigem === 'function') {
            ligarBuscaCartorioOrigem(newInput);
        }

        // Greptile P1 (PR #222): o cloneNode acima remove TODOS os listeners
        // do campo, incluindo os da M anterior registrados por
        // configurarMAnterior (origem_simples.js, issues #167/#187) — sem
        // reanexar, editar o nome não limpa o hidden `cartorio_origem_N` e a
        // busca sai com cartorio_id stale. O clone zera os listeners do
        // substituto, então reanexar aqui não acumula. NÃO chamar
        // configurarMAnterior(index): ele re-anexaria change/keyup também em
        // tipoSelect/numeroInput, que NÃO são clonados (acumulação a cada
        // toggle). O id é sempre `cartorio_origem_nome_<N>` — a primeira
        // linha usa `_0` nos templates (_area_origem_form.html); sem sufixo
        // numérico não há índice a reanexar.
        const match = newInput.id.match(/cartorio_origem_nome_(\d+)$/);
        if (match && typeof registrarListenersCartorioNomeMAnterior === 'function') {
            registrarListenersCartorioNomeMAnterior(parseInt(match[1], 10));
        }
    });
}

// Função auxiliar para obter ID do imóvel da URL
function obterImovelIdDaUrl() {
    const url = window.location.pathname;
    const match = url.match(/imovel\/(\d+)/);
    return match ? match[1] : null;
}

function formatarLocalizacaoCartorio(cartorio) {
    const cidade = cartorio.cidade || '-';
    const estado = cartorio.estado || '-';
    return `(${cidade}/${estado})`;
}

// Helper seguro contra XSS: monta sugestão de cartório usando createElement + textContent
// (não innerHTML) para escapar nome/cidade/UF vindos do backend (dado de usuário).
// Issue #227 r2 — P1: XSS armazenado no renderizador compartilhado.
function preencherSugestaoCartorio(div, cartorio) {
    const spanNome = document.createElement('span');
    spanNome.className = 'cartorio-nome';
    spanNome.textContent = cartorio.nome;
    
    const spanInfo = document.createElement('span');
    spanInfo.className = 'cartorio-info';
    spanInfo.textContent = formatarLocalizacaoCartorio(cartorio);
    
    div.appendChild(spanNome);
    div.appendChild(document.createTextNode(' '));
    div.appendChild(spanInfo);
}

// Função para mostrar sugestões do cartório da origem
function mostrarSugestoesCartorioOrigem(input, hidden, suggestions) {
    // Obter ID do imóvel da URL
    const imovelId = obterImovelIdDaUrl();
    
    if (!imovelId) {
        console.log('ID do imóvel não encontrado na URL');
        return;
    }
    
    // Issue #227 r3 — P2: se o campo já tem texto, a busca por digitação é
    // dona da lista. Retornar cedo evita que o histórico (agendado pelo
    // setTimeout de focus/click em ~100ms) apague resultados visíveis quando
    // o usuário colou/digitou dentro da janela.
    if (input.value.trim() !== '') {
        return;
    }
    
    // Fazer requisição para obter sugestões baseadas no histórico
    console.log('Fazendo requisição para:', `/dominial/cartorio-autocomplete/?imovel_id=${imovelId}&sugestoes=true`);
    // Issue #227 r2 — P2: capturar o valor do campo no momento do fetch para
    // descartar resposta obsoleta quando o usuário já mudou o input (setas/Enter
    // selecionariam cartório sem item visível).
    const valorNoFetch = input.value;
    
    fetch(`/dominial/cartorio-autocomplete/?imovel_id=${imovelId}&sugestoes=true&somente_cri=true`)
        .then(response => {
            console.log('Resposta recebida:', response.status);
            return response.json();
        })
        .then(data => {
            console.log('Dados recebidos:', data);
            
            // Issue #227 r2 — P2: descartar resposta obsoleta. Se o campo mudou
            // desde o fetch, o estado de teclado ficaria dessincronizado.
            if (input.value !== valorNoFetch) {
                console.log('Resposta de histórico descartada (campo mudou)');
                return;
            }
            
            suggestions.innerHTML = '';
            
            // Issue #227 r2 — P2: sincronizar também quando histórico é vazio,
            // para que currentSuggestions/índice/display não fiquem pendurados
            // de uma busca anterior.
            if (typeof suggestions._setCurrentSuggestions === 'function') {
                suggestions._setCurrentSuggestions(data.results || []);
            }
            
            if (data.results && data.results.length > 0) {

                // Mostrar título das sugestões
                const tituloDiv = document.createElement('div');
                tituloDiv.className = 'autocomplete-suggestion-title';
                tituloDiv.textContent = '💡 Cartórios usados recentemente:';
                suggestions.appendChild(tituloDiv);
                
                data.results.forEach(cartorio => {
                    const div = document.createElement('div');
                    div.className = 'autocomplete-suggestion sugestao';
                    preencherSugestaoCartorio(div, cartorio);
                    div.addEventListener('click', function() {
                        input.value = cartorio.nome;
                        hidden.value = cartorio.id;
                        suggestions.style.display = 'none';
                        input.classList.remove('error');
                    });
                    suggestions.appendChild(div);
                });

                suggestions.style.display = 'block';
                suggestions.style.zIndex = '9999';
                console.log('Sugestões exibidas');
                
                // Prevenir que as sugestões desapareçam imediatamente
                setTimeout(() => {
                    if (suggestions.style.display === 'block') {
                        console.log('Sugestões ainda visíveis após 500ms');
                    }
                }, 500);
            } else {
                console.log('Nenhuma sugestão encontrada');
                // Issue #227 r2 — P2: ocultar o div quando histórico é vazio
                // para não deixar display:block pendurado de busca anterior.
                suggestions.style.display = 'none';
            }
        })
        .catch(error => {
            console.error('Erro ao buscar sugestões de cartórios:', error);
        });
}

// ========================================
// FUNÇÕES PARA CAMPOS DE FIM DE CADEIA
// ========================================

// Função para controlar a visibilidade dos campos de fim de cadeia
function setupFimCadeiaToggle() {
    const fimCadeiaToggle = document.getElementById('fim_cadeia');
    const fimCadeiaContainer = document.getElementById('fim-cadeia-container');
    
    if (fimCadeiaToggle && fimCadeiaContainer) {
        // Função para alternar visibilidade
        function toggleFimCadeiaFields() {
            if (fimCadeiaToggle.checked) {
                fimCadeiaContainer.style.display = 'block';
            } else {
                fimCadeiaContainer.style.display = 'none';
            }
        }
        
        // Adicionar listener
        fimCadeiaToggle.addEventListener('change', toggleFimCadeiaFields);
        
        // Executar uma vez para definir estado inicial
        toggleFimCadeiaFields();
    }
}

// Função para controlar a visibilidade do campo de especificação
function setupTipoFimCadeiaSelect() {
    const tipoFimCadeiaSelect = document.getElementById('tipo_fim_cadeia');
    const especificacaoContainer = document.getElementById('especificacao-container');
    
    if (tipoFimCadeiaSelect && especificacaoContainer) {
        // Função para alternar visibilidade
        function toggleEspecificacaoField() {
            if (tipoFimCadeiaSelect.value === 'outra') {
                especificacaoContainer.style.display = 'block';
            } else {
                especificacaoContainer.style.display = 'none';
            }
        }
        
        // Adicionar listener
        tipoFimCadeiaSelect.addEventListener('change', toggleEspecificacaoField);
        
        // Executar uma vez para definir estado inicial
        toggleEspecificacaoField();
    }
}

// Inicializar campos de fim de cadeia quando a página carregar
document.addEventListener('DOMContentLoaded', function() {
    setupFimCadeiaToggle();
    setupTipoFimCadeiaSelect();
    setupFimCadeiaPorOrigem(); // Nova função para toggles por origem
});

// ========================================
// FUNÇÕES PARA CAMPOS DE FIM DE CADEIA POR ORIGEM
// ========================================

// Função para configurar toggles de fim de cadeia por origem
function setupFimCadeiaPorOrigem() {
    // Configurar todos os toggles existentes
    const toggles = document.querySelectorAll('.fim-cadeia-toggle');
    toggles.forEach(toggle => {
        setupFimCadeiaTogglePorOrigem(toggle);
    });
}

// Função para configurar um toggle específico por origem
function setupFimCadeiaTogglePorOrigem(toggle) {
    const origemIndex = toggle.value;
    const container = document.getElementById(`fim-cadeia-origem-container_${origemIndex}`);
    
    if (toggle && container) {
        function toggleFimCadeiaFields() {
            if (toggle.checked) {
                container.style.display = 'block';
            } else {
                container.style.display = 'none';
                // Limpar campos quando desmarcar
                const tipoSelect = container.querySelector('.tipo-fim-cadeia-select');
                const classificacaoSelect = container.querySelector('.classificacao-fim-cadeia-select');
                const especificacaoContainer = container.querySelector('.especificacao-container');
                const especificacaoTextarea = container.querySelector('.especificacao-fim-cadeia');
                const siglaContainer = container.querySelector('.sigla-patrimonio-container');
                const siglaSelect = container.querySelector('.sigla-patrimonio-publico-select');
                const infoAdicionalInput = container.querySelector('.info-adicional-fim-cadeia-input');

                if (tipoSelect) tipoSelect.value = '';
                if (classificacaoSelect) classificacaoSelect.value = '';
                if (especificacaoContainer) especificacaoContainer.style.display = 'none';
                if (especificacaoTextarea) especificacaoTextarea.value = '';
                // Destacamento do patrimônio público (issue #104)
                if (siglaContainer) siglaContainer.style.display = 'none';
                if (siglaSelect) siglaSelect.value = '';
                if (infoAdicionalInput) infoAdicionalInput.value = '';
            }
        }
        
        toggle.addEventListener('change', toggleFimCadeiaFields);
        toggleFimCadeiaFields(); // Estado inicial
    }
}

// Função para configurar selects de tipo de fim de cadeia por origem
function setupTipoFimCadeiaSelectPorOrigem(select) {
    if (!select) return;

    const origemIndex = select.id.replace('tipo_fim_cadeia_', '');
    const especificacaoContainer = document.getElementById(`especificacao-container_${origemIndex}`);
    const siglaContainer = document.getElementById(`sigla-patrimonio-container_${origemIndex}`);

    function toggleCamposPorTipo() {
        if (especificacaoContainer) {
            especificacaoContainer.style.display = select.value === 'outra' ? 'block' : 'none';
            if (select.value !== 'outra') {
                // Limpar especificação quando não for 'outra'
                const especificacaoTextarea = especificacaoContainer.querySelector('.especificacao-fim-cadeia');
                if (especificacaoTextarea) especificacaoTextarea.value = '';
            }
        }

        // Estado + informação adicional só valem para destacamento (issue #104)
        if (siglaContainer) {
            siglaContainer.style.display = select.value === 'destacamento_publico' ? 'block' : 'none';
        }
    }

    select.addEventListener('change', toggleCamposPorTipo);
    toggleCamposPorTipo(); // Estado inicial
}
