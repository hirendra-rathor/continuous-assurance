"""Allow passive Mermaid SVG, label markup, and bounded CSS at the browser boundary.

Unknown elements lose their entire subtree. CSS is parsed, then rebuilt from
approved declarations and root-scoped selectors; URL values can only name local
fragments. Mermaid strict mode and the serving CSP remain independent defenses.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

import tinycss2  # type: ignore[import-untyped]

from .errors import MermaidRenderError

SVG = "http://www.w3.org/2000/svg"
HTML = "http://www.w3.org/1999/xhtml"
XLINK = "http://www.w3.org/1999/xlink"
_FRAGMENT = re.compile(r"#[A-Za-z0-9_][A-Za-z0-9_.:-]*\Z")
_SVG_ELEMENTS = frozenset("""
    svg g defs style title desc a path rect circle ellipse line polyline polygon
    text tspan textPath foreignObject marker clipPath mask pattern use
    linearGradient radialGradient stop filter feDropShadow feGaussianBlur feOffset
    feBlend feColorMatrix feComposite feFlood feMerge feMergeNode
""".split())
_HTML_ELEMENTS = frozenset("div span p br b strong i em u s del code pre small sub sup ul ol li".split())
_COMMON = frozenset("id class role aria-label aria-labelledby aria-describedby aria-roledescription".split())
_SVG_ATTRIBUTES = frozenset("""
    viewBox preserveAspectRatio x y x1 y1 x2 y2 cx cy r rx ry d points dx dy
    width height transform textLength lengthAdjust rotate startOffset
    markerWidth markerHeight markerUnits refX refY orient
    clipPathUnits maskUnits maskContentUnits patternUnits patternContentUnits patternTransform
    gradientUnits gradientTransform spreadMethod offset fx fy fr
    filterUnits primitiveUnits in in2 result stdDeviation mode type values
    operator k1 k2 k3 k4
    data-id data-node data-edge data-et data-look data-points
""".split())
# No positioning, content generation, custom properties, animation, font loading,
# or resource-fetching shorthand. Mermaid's label and shape styling is passive.
_CSS_PROPERTIES = frozenset("""
    color background-color fill fill-opacity fill-rule stroke stroke-width
    stroke-opacity stroke-dasharray stroke-dashoffset stroke-linecap stroke-linejoin
    stroke-miterlimit opacity font-family font-size font-weight font-style
    font-variant text-anchor text-align text-decoration text-transform
    dominant-baseline alignment-baseline baseline-shift letter-spacing word-spacing
    white-space line-height display visibility overflow vertical-align
    width height min-width max-width min-height max-height margin margin-top
    margin-right margin-bottom margin-left padding padding-top padding-right
    padding-bottom padding-left border border-width border-style border-color
    border-radius border-bottom rx ry cursor pointer-events vector-effect
    paint-order shape-rendering text-rendering stop-color stop-opacity
    flood-color flood-opacity lighting-color filter clip-path mask
    marker-start marker-mid marker-end
""".split())
_URL_PROPERTIES = frozenset("fill stroke filter clip-path mask marker-start marker-mid marker-end".split())
_FUNCTIONS = frozenset("rgb rgba hsl hsla drop-shadow".split())


def sanitize_svg(root: ET.Element) -> None:
    if root.tag != f"{{{SVG}}}svg":
        raise MermaidRenderError("Mermaid output root is not SVG in the SVG namespace")
    root_id = root.get("id", "")
    stack = [(root, False)]
    while stack:
        element, in_label = stack.pop()
        namespace, name = _name(element.tag)
        for attribute, value in list(element.attrib.items()):
            attr_namespace, attr_name = _name(attribute)
            if attribute == "style":
                clean = _declarations(value)
                if clean:
                    element.set(attribute, clean)
                else:
                    del element.attrib[attribute]
            elif attr_name == "href" and attr_namespace in {"", XLINK}:
                if namespace != SVG or name not in {"a", "use", "textPath"} or not _FRAGMENT.fullmatch(value):
                    del element.attrib[attribute]
            elif attr_namespace:
                # Includes xml:base, foreign attributes and misleading on*/href names.
                del element.attrib[attribute]
            elif attr_name in _CSS_PROPERTIES and namespace == SVG:
                if not _safe_value(tinycss2.parse_component_value_list(value), attr_name):
                    del element.attrib[attribute]
            elif attr_name not in _COMMON and not (namespace == SVG and attr_name in _SVG_ATTRIBUTES):
                del element.attrib[attribute]
        if namespace == SVG and name == "style":
            element.text = _stylesheet(element.text or "", root_id)
            for child in list(element):
                element.remove(child)
            continue
        label_children = in_label or name == "foreignObject"
        retained = []
        for child in element:
            child_namespace, child_name = _name(child.tag)
            allowed = ((child_namespace == SVG and child_name in _SVG_ELEMENTS and not label_children)
                       or (child_namespace == HTML and child_name in _HTML_ELEMENTS and label_children))
            if allowed:
                retained.append(child)
                stack.append((child, label_children))
            else:
                # Keep text following a removed subtree, but never reinterpret its body.
                if retained:
                    sibling = retained[-1]
                    sibling.tail = (sibling.tail or "") + (child.tail or "")
                else:
                    element.text = (element.text or "") + (child.tail or "")
        element[:] = retained


def _name(value: str) -> tuple[str, str]:
    if value.startswith("{"):
        namespace, local = value[1:].split("}", 1)
        return namespace, local
    return "", value


def _safe_value(tokens, property_name: str, *, function_depth: int = 0) -> bool:
    for token in tokens:
        if token.type in {"whitespace", "ident", "number", "percentage", "dimension", "hash", "string"}:
            continue
        if token.type == "literal" and token.value in {",", "/", "+", "-"}:
            continue
        if token.type == "url":
            if property_name in _URL_PROPERTIES and _FRAGMENT.fullmatch(token.value):
                continue
        if token.type == "function":
            if token.lower_name == "url" and property_name in _URL_PROPERTIES:
                args = [t for t in token.arguments if t.type != "whitespace"]
                if len(args) == 1 and args[0].type == "string" and _FRAGMENT.fullmatch(args[0].value):
                    continue
            # A shadow can contain a color function; no supported value needs
            # deeper function nesting or arbitrary recursive CSS expressions.
            elif (function_depth < 2 and token.lower_name in _FUNCTIONS
                  and _safe_value(token.arguments, "color", function_depth=function_depth + 1)):
                continue
        return False
    return bool(tokens)


def _declarations(source) -> str:
    declarations = []
    for item in tinycss2.parse_declaration_list(source, skip_comments=True, skip_whitespace=True):
        if (item.type == "declaration" and item.lower_name in _CSS_PROPERTIES
                and _safe_value(item.value, item.lower_name)):
            declarations.append(item)
    return tinycss2.serialize(declarations)


def _stylesheet(source: str, root_id: str) -> str:
    rules = []
    for rule in tinycss2.parse_stylesheet(source, skip_comments=True, skip_whitespace=True):
        # @import, @font-face, @keyframes and nested rules grant no capability.
        if rule.type != "qualified-rule" or not _scoped_selectors(rule.prelude, root_id):
            continue
        declarations = _declarations(rule.content)
        if declarations:
            rules.append(tinycss2.serialize(rule.prelude) + "{" + declarations + "}")
    return "".join(rules)


def _scoped_selectors(tokens, root_id: str) -> bool:
    selectors: list[list[Any]] = [[]]
    for token in tokens:
        if token.type == "literal" and token.value == ",":
            selectors.append([])
        elif token.type not in {"whitespace", "comment"} or selectors[-1]:
            selectors[-1].append(token)
    for selector in selectors:
        if not selector or selector[0].type != "hash" or selector[0].value != root_id:
            return False
        for token in selector[1:]:
            if token.type in {"whitespace", "ident", "hash"}:
                continue
            if token.type == "literal" and token.value in {".", ":", ">", "*"}:
                continue
            if token.type == "[] block" and all(
                t.type in {"ident", "string", "whitespace"}
                or (t.type == "literal" and t.value in {"=", "$=", "^=", "*=", "~=", "|="})
                for t in token.content
            ):
                continue
            return False
    return bool(root_id)
