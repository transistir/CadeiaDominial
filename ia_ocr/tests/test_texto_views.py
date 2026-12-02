"""Fachada dos cenários da tela de confirmação de texto OCR."""

from .base_texto import TelaTextoBase
from .test_texto_views_permissao_render import (
    PermissaoTelaTextoTestParte,
    RenderTelaTextoTestParte,
)
from .test_texto_views_contrato_html_js import (
    ContratoHtmlJsTestParte,
)
from .test_texto_views_confirmar_autoextrair import (
    ConfirmarPaginaViewTestParte,
    ExtracaoExplicitaTelaTextoTestParte,
    ExtracaoCliqueExplicitoTestParte,
)


class PermissaoTelaTextoTest(PermissaoTelaTextoTestParte, TelaTextoBase):
    """Nome preservado para os ids deste cenário."""


class RenderTelaTextoTest(RenderTelaTextoTestParte, TelaTextoBase):
    """Nome preservado para os ids deste cenário."""


class ContratoHtmlJsTest(ContratoHtmlJsTestParte, TelaTextoBase):
    """Nome preservado para os ids deste cenário."""


class ConfirmarPaginaViewTest(ConfirmarPaginaViewTestParte, TelaTextoBase):
    """Nome preservado para os ids deste cenário."""


class ExtracaoExplicitaTelaTextoTest(ExtracaoExplicitaTelaTextoTestParte, TelaTextoBase):
    """Nome preservado para os testes do fluxo explícito."""


class ExtracaoCliqueExplicitoTest(ExtracaoCliqueExplicitoTestParte, TelaTextoBase):
    """Nome preservado para os ids deste cenário."""
