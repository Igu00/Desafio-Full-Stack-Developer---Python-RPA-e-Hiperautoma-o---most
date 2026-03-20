from abc import ABC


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


class Locators(ABC):

    # Cookie bar
    BOTAO_ACEITAR_COOKIES = 'button:has-text("Aceitar todos")'
    COOKIE_BAR = '#footer-brasil'

    # Página inicial - Portal da Transparência
    LINK_PESSOA_FISICA = '#link-consulta-pessoa-fisica'
    BOTAO_ACESSAR_BUSCA = '#button-consulta-pessoa-fisica'

    # Página de busca
    INPUT_BUSCA = '#termo'
    BOTAO_EXPANDIR_FILTROS = 'button[aria-controls="box-busca-refinada"]'
    BOTAO_CONSULTAR = '#btnConsultarPF'
    BOTAO_LIMPAR_FILTROS = '#btnLimparFiltrosPF'

    # Resultados da busca
    CONTAINER_RESULTADOS = '#resultados'
    LINK_PRIMEIRO_RESULTADO = '#resultados a.link-busca-nome:first-of-type'

    # Página de detalhes - Pessoa Física
    CAMPO_NOME = 'div.col-sm-4:has(strong:text-is("Nome")) span'
    CAMPO_CPF = 'div.col-sm-3:has(strong:text-is("CPF")) span'
    CAMPO_LOCALIDADE = 'div.col-sm-3:has(strong:text-is("Localidade")) span'

    # Seção de recebimentos de recursos
    BOTAO_EXPANDIR_RECEBIMENTOS = 'button[aria-controls="accordion-recebimentos-recursos"]'
    CONTAINER_RECEBIMENTOS = 'div.box-ficha__resultados'
    BLOCOS_BENEFICIO = 'div.box-ficha__resultados div.br-table'
    LINK_DETALHAR_GENERICO = 'a.br-button'

    # Captcha Amazon
    BOTAO_CAPTCHA = '#amzn-captcha-verify-button'
    CAPTCHA_CONTAINER = '#captcha-container'

    # Página de detalhe do benefício
    ACCORDION_DETALHE = '#accordion1'
    CONTEUDO_DETALHE = '#detalhe'
    TABELA_DETALHE = '#tabelaDetalhe'
    LINHAS_DETALHE = '#tabelaDetalhe tbody tr'
    HEADERS_DETALHE = '#tabelaDetalhe thead th'
    BOTAO_PAGINACAO_COMPLETA = '#btnPaginacaoCompleta'
