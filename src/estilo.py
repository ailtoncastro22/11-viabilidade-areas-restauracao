"""Identidade visual dos gráficos do portfólio (mesmas cores do site) e formatação de números em pt-BR.

Uso:
    import estilo
    estilo.aplicar()
    ax.yaxis.set_major_formatter(estilo.fmt_reais("mi"))
"""
import matplotlib as mpl
from cycler import cycler
from matplotlib.ticker import FuncFormatter

TINTA, SUAVE, LINHA = "#15241C", "#4B5A50", "#DDD7C6"
VERDE, AZUL, OCRE, TERRA, CINZA = "#1F5E3F", "#1E5A70", "#B8860B", "#A0522D", "#9A9A8E"
VERMELHO, AMARELO = "#B23A1E", "#D9A21B"
PALETA = [VERDE, AZUL, OCRE, TERRA, "#6B9A78", "#79A6B8", "#D9B66A", "#C99278", "#8C8C7E", "#45624F"]
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def aplicar():
    mpl.rcParams.update({
        "axes.prop_cycle": cycler(color=PALETA),
        "axes.edgecolor": SUAVE, "axes.labelcolor": SUAVE, "axes.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.titlelocation": "left", "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlecolor": TINTA,
        "axes.titlepad": 10, "axes.labelsize": 9.5,
        "axes.grid": True, "axes.grid.axis": "y", "grid.color": LINHA, "grid.linewidth": 0.6, "axes.axisbelow": True,
        "xtick.color": SUAVE, "ytick.color": SUAVE, "xtick.labelsize": 9, "ytick.labelsize": 9,
        "legend.frameon": False, "legend.fontsize": 9,
        "figure.facecolor": "white", "savefig.facecolor": "white", "savefig.dpi": 130, "savefig.bbox": "tight",
        "figure.titleweight": "bold", "figure.titlesize": 13,
    })


def numero(v, casas=0):
    """1234.5 -> '1.234,5'."""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_num(casas=0):
    return FuncFormatter(lambda v, _: numero(v, casas))


def fmt_reais(escala="", casas=None):
    """Eixo em reais: escala '' (R$ 1.234), 'mil' (R$ 12 mil) ou 'mi' (R$ 2,5 mi)."""
    div = {"": 1, "mil": 1e3, "mi": 1e6}[escala]

    def f(v, _):
        x = v / div
        c = casas if casas is not None else (0 if float(x).is_integer() else 1)
        return f"R$ {numero(x, c)}" + (f" {escala}" if escala else "")
    return FuncFormatter(f)


def fmt_pct(casas=0):
    return FuncFormatter(lambda v, _: f"{numero(v, casas)}%")
