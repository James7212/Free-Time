"""Small figures in the house style (ink on paper, the chart's own typeface), as SVG."""
import os
FONTS = os.path.abspath("fonts")
INK = "#1a1814"; PAPER = "#f6f0df"
_N = [0]


def lineplot(series, xlim, ylim, xticks, yticks, width=1500, height=520, xlabel="", ylabel="", title="",
             margins=(92, 30, 40, 74), legend=None, zero=None, embed_fonts=True, notes=()):
    """series: [(x, y, style)] with style a dict(width=, dash=, color=, dots=bool). ticks: [(value, label)]."""
    L, R, T, Bm = margins
    pw, ph = width - L - R, height - T - Bm
    sx = lambda x: L + (x - xlim[0]) / (xlim[1] - xlim[0]) * pw
    sy = lambda y: T + (1 - (y - ylim[0]) / (ylim[1] - ylim[0])) * ph
    font = (f"@font-face{{font-family:'OS';src:url('file://{FONTS}/OldStandardTT-normal-400.ttf')}}"
            f"@font-face{{font-family:'OS';font-style:italic;src:url('file://{FONTS}/OldStandardTT-italic-400.ttf')}}") if embed_fonts else ""
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
         f"<style>{font}text{{font-family:'OS',serif;fill:{INK};font-size:21px}}.i{{font-style:italic}}</style>",
         f'<rect width="{width}" height="{height}" fill="{PAPER}"/>',
         f'<rect x="{L}" y="{T}" width="{pw}" height="{ph}" fill="none" stroke="{INK}" stroke-width="1.3"/>']
    for v, lab in xticks:
        o.append(f'<path d="M{sx(v):.1f},{T + ph}v8" stroke="{INK}" stroke-width="1.1"/><text x="{sx(v):.1f}" y="{T + ph + 30}" text-anchor="middle">{lab}</text>')
    for v, lab in yticks:
        o.append(f'<path d="M{L},{sy(v):.1f}h-8" stroke="{INK}" stroke-width="1.1"/><text x="{L - 13}" y="{sy(v) + 7:.1f}" text-anchor="end">{lab}</text>')
    if zero is not None:
        o.append(f'<path d="M{L},{sy(zero):.1f}h{pw}" stroke="{INK}" stroke-width="0.6" stroke-dasharray="2 5"/>')
    _N[0] += 1
    o.append(f'<clipPath id="pc{_N[0]}{width}{height}{len(series)}{int(abs(ylim[1]) * 10)}"><rect x="{L}" y="{T}" width="{pw}" height="{ph}"/></clipPath><g clip-path="url(#pc{_N[0]}{width}{height}{len(series)}{int(abs(ylim[1]) * 10)})">')
    for x, y, st in series:
        col = st.get("color", INK)
        if st.get("dots"):
            o.append("".join(f'<circle cx="{sx(a):.1f}" cy="{sy(b):.1f}" r="{st.get("r", 3)}" fill="{st.get("fill", col)}" stroke="{col}" stroke-width="1"/>' for a, b in zip(x, y)))
        else:
            d = "M" + " ".join(f"{sx(a):.1f},{sy(b):.1f}" for a, b in zip(x, y))
            dash = f' stroke-dasharray="{st["dash"]}"' if st.get("dash") else ""
            o.append(f'<path d="{d}" fill="none" stroke="{col}" stroke-width="{st.get("width", 1.4)}"{dash} stroke-linejoin="round"/>')
    o.append("</g>")
    for (x, y, text, anchor) in notes:
        o.append(f'<text class="i" x="{sx(x):.1f}" y="{sy(y):.1f}" text-anchor="{anchor}">{text}</text>')
    if xlabel: o.append(f'<text class="i" x="{L + pw / 2}" y="{height - 12}" text-anchor="middle">{xlabel}</text>')
    if ylabel: o.append(f'<text class="i" transform="translate(26,{T + ph / 2}) rotate(-90)" text-anchor="middle">{ylabel}</text>')
    if title: o.append(f'<text x="{L + 12}" y="{T + 30}" class="i">{title}</text>')
    o.append("</svg>")
    return "\n".join(o)
