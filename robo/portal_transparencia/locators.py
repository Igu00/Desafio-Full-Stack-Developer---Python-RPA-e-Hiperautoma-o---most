FILTROS_DISPONIVEIS = {
    "servidores e pensionistas":             'label[for="servidorPublico"]',
    "beneficiario de programa social":       'label[for="beneficiarioProgramaSocial"]',
    "portador de cartao de pagamento do governo federal": 'label[for="portadorCPGF"]',
    "portador de cartao da defesa civil":    'label[for="portadorCPDC"]',
    "possui sancao vigente":                 'label[for="sancaoVigente"]',
    "ocupante de imovel funcional":          'label[for="ocupanteImovelFuncional"]',
    "possui contrato com o governo federal": 'label[for="possuiContrato"]',
    "favorecido de recurso publico":         'label[for="favorecidoRecurso"]',
    "emitente nfe":                          'label[for="emitenteNfe"]',
}


class Locators:

    BOTAO_ACESSAR_BUSCA = '#button-consulta-pessoa-fisica'

    INPUT_BUSCA = '#termo'
    BOTAO_EXPANDIR_FILTROS = 'button[aria-controls="box-busca-refinada"]'
    BOTAO_CONSULTAR = '#btnConsultarPF'

    CONTAINER_RESULTADOS = '#resultados'
    CONTADOR_RESULTADOS = '#countResultados'
    LINK_PRIMEIRO_RESULTADO = '#resultados a.link-busca-nome'

    CAMPO_NOME = 'div.col-sm-4:has(strong:text-is("Nome")) span'
    CAMPO_CPF = 'div.col-sm-3:has(strong:text-is("CPF")) span'
    CAMPO_LOCALIDADE = 'div.col-sm-3:has(strong:text-is("Localidade")) span'

    BOTAO_EXPANDIR_RECEBIMENTOS = 'button[aria-controls="accordion-recebimentos-recursos"]'
    BLOCOS_BENEFICIO = 'div.box-ficha__resultados div.br-table'

    BOTAO_CAPTCHA = '#amzn-captcha-verify-button'

    ACCORDION_DETALHE = '#accordion1'
    TABELA_DETALHE = 'table[id^="tabelaDetalhe"]'
    HEADERS_TABELA = '#{id} thead th'
    LINHAS_TABELA = '#{id} tbody tr'
    SELECT_TAMANHO_PAGINA = 'select[name="{id}_length"]'
    BOTAO_PROXIMA_PAGINA = 'li#{id}_next'
