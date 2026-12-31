"""Reusable Sandwich loading animation.

The loader is a pure SVG/CSS component. It tells one looped story:

1. a side-view sandwich separates into its layers and settles back;
2. the view cuts to a top-down burger;
3. the burger fans out into a labelled ingredient row, left to right;
4. the row gathers back into the burger and the loop restarts.

No JavaScript, timers or external assets are involved. The same markup is
used for the first-open overlay and for inline loading cards around slow work.
"""

from __future__ import annotations

from contextlib import contextmanager
import html
import time
from typing import Iterator

import streamlit as st

# One loop of the animation, in seconds. The CSS below uses percentages of
# this duration so the two views stay in step.
LOOP_SECONDS = 5.0

# Keep fast inline operations from flashing the loader in and out unnoticed.
MIN_VISIBLE_SECONDS = 0.8

LOADER_SVG = """
<svg viewBox="0 0 420 220" role="presentation" focusable="false" xmlns="http://www.w3.org/2000/svg">
  <g class="ldr-side">
    <g class="ldr-side-layer" style="--split:-22px;--ldr-delay:0s">
      <path d="M150 62 C150 40 174 28 210 28 C246 28 270 40 270 62 C270 66 267 68 263 68 L157 68 C153 68 150 66 150 62 Z" fill="#E9B26B" stroke="#C98A45" stroke-width="1.8"/>
      <path d="M156 60 C172 54 190 52 210 52 C230 52 248 54 264 60" fill="none" stroke="#C98A45" stroke-width="1.2" opacity=".55"/>
      <ellipse cx="180" cy="50" rx="4.4" ry="1.7" fill="#FFF3D6" transform="rotate(-18 180 50)"/>
      <ellipse cx="204" cy="42" rx="4.4" ry="1.7" fill="#FFF3D6" transform="rotate(-8 204 42)"/>
      <ellipse cx="230" cy="44" rx="4.4" ry="1.7" fill="#FFF3D6" transform="rotate(10 230 44)"/>
      <ellipse cx="250" cy="54" rx="4.2" ry="1.6" fill="#FFF3D6" transform="rotate(18 250 54)"/>
      <ellipse cx="194" cy="60" rx="3.8" ry="1.4" fill="#FFF3D6"/>
      <ellipse cx="220" cy="59" rx="3.8" ry="1.4" fill="#FFF3D6"/>
    </g>
    <g class="ldr-side-layer" style="--split:-13px;--ldr-delay:.04s">
      <path d="M142 86 C150 76 160 76 168 84 C176 78 186 78 194 84 C202 78 212 78 220 84 C228 78 238 78 246 84 C254 78 264 78 272 84 C276 80 279 82 281 86 L278 94 C270 99 262 98 256 92 C248 98 238 98 230 92 C222 98 212 98 204 92 C196 98 186 98 178 92 C170 98 160 98 154 92 C148 97 144 96 142 92 Z" fill="#8FBF7F" stroke="#6A9C5C" stroke-width="1.8"/>
      <path d="M164 86 C172 90 180 90 188 86 M204 87 C212 91 220 91 228 87 M244 87 C252 91 260 91 268 87" fill="none" stroke="#6A9C5C" stroke-width="1.1" opacity=".55"/>
    </g>
    <g class="ldr-side-layer" style="--split:-5px;--ldr-delay:.08s">
      <rect x="152" y="100" width="116" height="14" rx="7" fill="#E27D60" stroke="#C45F46" stroke-width="1.8"/>
      <rect x="158" y="103" width="104" height="8" rx="4" fill="#EE9A80" opacity=".65"/>
      <ellipse cx="178" cy="107" rx="3.2" ry="1.5" fill="#F8D3A6"/>
      <ellipse cx="202" cy="107" rx="3.2" ry="1.5" fill="#F8D3A6"/>
      <ellipse cx="226" cy="107" rx="3.2" ry="1.5" fill="#F8D3A6"/>
      <ellipse cx="248" cy="107" rx="2.8" ry="1.3" fill="#F8D3A6"/>
    </g>
    <g class="ldr-side-layer" style="--split:5px;--ldr-delay:.12s">
      <path d="M146 116 Q146 114 148 114 L272 114 Q274 114 274 116 L274 126 L264 126 C261 136 253 138 251 130 C250 126 246 126 243 126 L214 126 C211 138 200 141 198 130 C197 126 193 126 190 126 L164 126 C161 138 151 140 149 130 C148 126 146 126 146 124 Z" fill="#F2C14E" stroke="#D3A12F" stroke-width="1.8"/>
      <circle cx="176" cy="121" r="2.2" fill="#E3AE35"/>
      <circle cx="222" cy="121" r="2.6" fill="#E3AE35"/>
      <circle cx="258" cy="122" r="1.7" fill="#E3AE35"/>
    </g>
    <g class="ldr-side-layer" style="--split:13px;--ldr-delay:.16s">
      <rect x="150" y="142" width="120" height="18" rx="9" fill="#8D6040" stroke="#6F472B" stroke-width="1.8"/>
      <path d="M164 147 H256 M164 151 H256 M164 155 H256" stroke="#6F472B" stroke-width="1.8" stroke-linecap="round" stroke-dasharray="12 9" opacity=".5"/>
    </g>
    <g class="ldr-side-layer" style="--split:22px;--ldr-delay:.2s">
      <path d="M146 168 L274 168 L274 180 C274 186 269 190 263 191 L157 191 C151 190 146 186 146 180 Z" fill="#E5A85E" stroke="#C48643" stroke-width="1.8"/>
      <path d="M154 176 H266" stroke="#C48643" stroke-width="1.2" opacity=".5"/>
    </g>
  </g>

  <g class="ldr-top">
    <g class="ldr-top-layer" style="--tx:167px;--sc:0.3611;--ldr-delay:.2s">
      <circle cx="210" cy="100" r="72" fill="#E5A85E" stroke="#C48643" stroke-width="2"/>
      <circle cx="210" cy="100" r="66" fill="none" stroke="#C48643" stroke-width="1.2" opacity=".45"/>
    </g>
    <g class="ldr-top-layer" style="--tx:100px;--sc:0.3333;--ldr-delay:.16s">
      <circle cx="210" cy="100" r="66" fill="#8D6040" stroke="#6F472B" stroke-width="2"/>
      <circle cx="180" cy="86" r="3" fill="#B98862" opacity=".65"/>
      <circle cx="232" cy="80" r="2.6" fill="#B98862" opacity=".65"/>
      <circle cx="248" cy="120" r="3" fill="#B98862" opacity=".65"/>
      <circle cx="190" cy="126" r="2.6" fill="#B98862" opacity=".65"/>
    </g>
    <g class="ldr-top-layer" style="--tx:33px;--sc:0.4231;--ldr-delay:.12s">
      <rect x="158" y="48" width="104" height="104" rx="18" fill="#F2C14E" stroke="#D3A12F" stroke-width="2"/>
      <circle cx="190" cy="80" r="5" fill="#E3AE35"/>
      <circle cx="234" cy="118" r="6" fill="#E3AE35"/>
      <circle cx="246" cy="76" r="3.6" fill="#E3AE35"/>
    </g>
    <g class="ldr-top-layer" style="--tx:-34px;--sc:0.4074;--ldr-delay:.08s">
      <circle cx="210" cy="100" r="54" fill="#E27D60" stroke="#C45F46" stroke-width="2"/>
      <circle cx="210" cy="100" r="45" fill="#EE9A80" opacity=".55"/>
      <ellipse cx="210" cy="72" rx="4" ry="2.4" fill="#F8D3A6"/>
      <ellipse cx="232" cy="80" rx="4" ry="2.4" fill="#F8D3A6" transform="rotate(38 232 80)"/>
      <ellipse cx="240" cy="104" rx="4" ry="2.4" fill="#F8D3A6" transform="rotate(90 240 104)"/>
      <ellipse cx="228" cy="126" rx="4" ry="2.4" fill="#F8D3A6" transform="rotate(142 228 126)"/>
      <ellipse cx="205" cy="132" rx="4" ry="2.4" fill="#F8D3A6"/>
      <ellipse cx="184" cy="120" rx="4" ry="2.4" fill="#F8D3A6" transform="rotate(-142 184 120)"/>
      <ellipse cx="180" cy="96" rx="4" ry="2.4" fill="#F8D3A6" transform="rotate(-90 180 96)"/>
      <ellipse cx="192" cy="78" rx="4" ry="2.4" fill="#F8D3A6" transform="rotate(-38 192 78)"/>
    </g>
    <g class="ldr-top-layer" style="--tx:-101px;--sc:0.2785;--ldr-delay:.04s">
      <circle cx="210" cy="100" r="79" fill="#8FBF7F" stroke="#6A9C5C" stroke-width="2"/>
      <circle cx="210" cy="100" r="68" fill="none" stroke="#6A9C5C" stroke-width="1.4" stroke-dasharray="4 5" opacity=".65"/>
    </g>
    <g class="ldr-top-layer" style="--tx:-168px;--sc:0.3514;--ldr-delay:0s">
      <circle cx="210" cy="100" r="74" fill="#E9B26B" stroke="#C98A45" stroke-width="2"/>
      <ellipse cx="186" cy="72" rx="6.5" ry="2.4" fill="#FFF3D6" transform="rotate(-18 186 72)"/>
      <ellipse cx="218" cy="62" rx="6.5" ry="2.4" fill="#FFF3D6" transform="rotate(-6 218 62)"/>
      <ellipse cx="248" cy="78" rx="6.5" ry="2.4" fill="#FFF3D6" transform="rotate(20 248 78)"/>
      <ellipse cx="178" cy="102" rx="6.5" ry="2.4" fill="#FFF3D6" transform="rotate(-80 178 102)"/>
      <ellipse cx="238" cy="112" rx="6.5" ry="2.4" fill="#FFF3D6" transform="rotate(70 238 112)"/>
      <ellipse cx="210" cy="128" rx="6.5" ry="2.4" fill="#FFF3D6"/>
      <ellipse cx="210" cy="90" rx="6" ry="2.2" fill="#FFF3D6"/>
    </g>
    <g class="ldr-row-labels">
      <text x="42" y="152" text-anchor="middle" style="--ldr-delay:0s">TOP BUN</text>
      <text x="109" y="152" text-anchor="middle" style="--ldr-delay:.04s">LETTUCE</text>
      <text x="176" y="152" text-anchor="middle" style="--ldr-delay:.08s">TOMATO</text>
      <text x="243" y="152" text-anchor="middle" style="--ldr-delay:.12s">CHEESE</text>
      <text x="310" y="152" text-anchor="middle" style="--ldr-delay:.16s">PATTY</text>
      <text x="377" y="152" text-anchor="middle" style="--ldr-delay:.2s">BOTTOM BUN</text>
    </g>
  </g>
</svg>
"""


def loader_html(
    label: str = "Loading…",
    variant: str = "inline",
    mode: str = "split",
) -> str:
    """Return loader markup for Streamlit's ``st.markdown``.

    ``mode="split"`` is the analytics story (take the burger apart).
    ``mode="assemble"`` is the CRM story (bring the ingredients together).
    """
    safe_label = html.escape(str(label))
    safe_mode = "assemble" if str(mode).strip().lower() == "assemble" else "split"
    card = (
        f'<div class="sandwich-loader ldr-mode-{safe_mode}" role="status" aria-live="polite">'
        '<div class="loader-art" aria-hidden="true">'
        f"{LOADER_SVG}"
        "</div>"
        '<div class="loader-caption"><span class="loader-pulse"></span>'
        f"{safe_label}</div>"
        "</div>"
    )
    if variant == "intro":
        return f'<div class="loader-intro">{card}</div>'
    return card


@contextmanager
def loading(label: str = "Loading…", mode: str = "split") -> Iterator[None]:
    """Show an inline loader while a blocking Streamlit operation runs."""
    slot = st.empty()
    slot.markdown(loader_html(label, mode=mode), unsafe_allow_html=True)
    started = time.monotonic()
    try:
        yield
    finally:
        remaining = MIN_VISIBLE_SECONDS - (time.monotonic() - started)
        if remaining > 0:
            time.sleep(remaining)
        slot.empty()
